"""Offering a visit: the cleaner decides, the first acceptance wins, and nothing is lost on the way."""
from datetime import date, datetime, timedelta

import pytest

import db
import offering
import repository as repo
from messages import offer_message

MONDAY = date(2026, 11, 30)
DAY = MONDAY.isoformat()
SARA, MIKKO, NOORA, JARI = 1, 4, 5, 6
NOW = datetime(2026, 11, 30, 7, 30, tzinfo=db.TIMEZONE)


@pytest.fixture
def path(tmp_path):
    path = tmp_path / "offers.sqlite3"
    db.init_db(path, MONDAY)
    con = db.connect(path)
    repo.register_absence(con, SARA, DAY, DAY)
    con.close()
    return path


@pytest.fixture
def con(path):
    connection = db.connect(path)
    yield connection
    connection.close()


def visit_of(con, customer_name):
    ctx = repo.load_day(con, DAY)
    return next(v for v in ctx.visits if ctx.customers[v.customer_id].name == customer_name)


def offers(con, customer_name):
    return [(o.cleaner_id, o.round, o.status) for o in repo.offers_for_visit(con, visit_of(con, customer_name).id)]


def offer_id(con, customer_name, cleaner_id):
    return next(o.id for o in repo.offers_for_visit(con, visit_of(con, customer_name).id) if o.cleaner_id == cleaner_id)


def test_first_round_goes_only_to_the_best_suggestion(con):
    offering.start(con, visit_of(con, "Nieminen"), NOW)
    assert offers(con, "Nieminen") == [(JARI, 1, "open")]
    assert repo.get_offer(con, offer_id(con, "Nieminen", JARI)).expires_at == "2026-11-30 08:00:00"


def test_decline_sends_the_next_round_to_the_next_two(con):
    offering.start(con, visit_of(con, "Nieminen"), NOW)
    offering.decline(con, offer_id(con, "Nieminen", JARI), NOW)
    assert offers(con, "Nieminen") == [(JARI, 1, "declined"), (MIKKO, 2, "open"), (NOORA, 2, "open")]


def test_decline_stores_no_reason(con):
    columns = {row["name"] for row in con.execute("PRAGMA table_info(offers)")}
    assert columns == {"id", "visit_id", "cleaner_id", "round", "status", "sent_at", "expires_at"}


def test_acceptance_gives_the_visit_and_closes_the_other_offers(con):
    offering.start(con, visit_of(con, "Nieminen"), NOW)
    offering.decline(con, offer_id(con, "Nieminen", JARI), NOW)
    offering.accept(con, offer_id(con, "Nieminen", NOORA), NOW)
    assert visit_of(con, "Nieminen").cleaner_id == NOORA
    assert offers(con, "Nieminen") == [(JARI, 1, "declined"), (MIKKO, 2, "cancelled"), (NOORA, 2, "accepted")]
    assert repo.decision_log(con)[0]["new_cleaner"] == "Noora P."
    with pytest.raises(repo.OfferClosed):
        offering.accept(con, offer_id(con, "Nieminen", MIKKO), NOW)


def test_only_the_first_of_two_simultaneous_acceptances_wins(path):
    setup = db.connect(path)
    offering.start(setup, visit_of(setup, "Nieminen"), NOW)
    offering.decline(setup, offer_id(setup, "Nieminen", JARI), NOW)
    mikko_offer, noora_offer = offer_id(setup, "Nieminen", MIKKO), offer_id(setup, "Nieminen", NOORA)
    setup.close()
    mikko, noora = db.connect(path), db.connect(path)  # two phones
    try:
        visit = visit_of(mikko, "Nieminen")
        stale_offer = repo.get_offer(mikko, mikko_offer)   # Mikko's request has read everything ...
        offering.accept(noora, noora_offer, NOW)            # ... but Noora's acceptance is saved first
        with pytest.raises(repo.OfferClosed):
            repo.accept_offer(mikko, stale_offer, visit, "Mikko")
        assert visit_of(mikko, "Nieminen").cleaner_id == NOORA
        assert mikko.execute("SELECT COUNT(*) FROM decision_log WHERE action = 'offer_accepted'").fetchone()[0] == 1
    finally:
        mikko.close()
        noora.close()


def test_acceptance_is_saved_only_if_the_visit_is_unchanged(con):
    offering.start(con, visit_of(con, "Nieminen"), NOW)
    offering.decline(con, offer_id(con, "Nieminen", JARI), NOW)
    offer, visit = repo.get_offer(con, offer_id(con, "Nieminen", MIKKO)), visit_of(con, "Nieminen")
    con.execute("UPDATE visits SET cleaner_id = ? WHERE id = ?", (NOORA, visit.id))  # changed after reading
    con.commit()
    with pytest.raises(repo.AlreadyHandled):
        repo.accept_offer(con, offer, visit, "Mikko")
    assert repo.get_offer(con, offer.id).status == "open"  # the whole acceptance was rolled back
    assert visit_of(con, "Nieminen").cleaner_id == NOORA


def test_expired_rounds_move_on_and_finally_return_the_visit_to_the_supervisor(con):
    offering.start(con, visit_of(con, "Nieminen"), NOW)
    later = NOW + timedelta(minutes=offering.RESPONSE_MINUTES)
    offering.expire_due(con, later)
    assert offers(con, "Nieminen") == [(JARI, 1, "expired"), (MIKKO, 2, "open"), (NOORA, 2, "open")]
    offering.expire_due(con, later + timedelta(minutes=offering.RESPONSE_MINUTES))
    assert [status for _, _, status in offers(con, "Nieminen")] == ["expired"] * 3
    ctx = repo.load_day(con, DAY)
    assert visit_of(con, "Nieminen") in repo.visits_needing_action(ctx)
    assert not offering.can_start(con, visit_of(con, "Nieminen"), ctx)  # offered once; now the supervisor decides


def test_expired_offer_cannot_be_accepted(con):
    offering.start(con, visit_of(con, "Nieminen"), NOW)
    with pytest.raises(repo.OfferClosed):
        offering.accept(con, offer_id(con, "Nieminen", JARI), NOW + timedelta(hours=1))
    assert visit_of(con, "Nieminen").cleaner_id == SARA


def test_acceptance_checks_the_rules_again(con):
    offering.start(con, visit_of(con, "Nieminen"), NOW)
    offering.decline(con, offer_id(con, "Nieminen", JARI), NOW)
    offering.start(con, visit_of(con, "Salo"), NOW)        # Mikko gets the new order 10-13 ...
    offering.accept(con, offer_id(con, "Salo", MIKKO), NOW)
    with pytest.raises(offering.NoLongerFits):           # ... so Nieminen 12-14:30 no longer fits him
        offering.accept(con, offer_id(con, "Nieminen", MIKKO), NOW)
    assert (MIKKO, 2, "cancelled") in offers(con, "Nieminen")
    assert visit_of(con, "Nieminen").cleaner_id == SARA


def test_direct_choice_by_supervisor_cancels_open_offers(con):
    offering.start(con, visit_of(con, "Nieminen"), NOW)
    repo.assign(con, visit_of(con, "Nieminen"), MIKKO, "sovittu puhelimessa")
    assert offers(con, "Nieminen") == [(JARI, 1, "cancelled")]


def test_visit_without_suitable_cleaners_cannot_be_offered(con):
    with pytest.raises(repo.AlreadyHandled):
        offering.start(con, visit_of(con, "Lindholm"), NOW)


def test_offer_message_hides_customer_name_and_access(con):
    ctx = repo.load_day(con, DAY)
    visit = visit_of(con, "Nieminen")
    text = offer_message(visit, ctx.customers[visit.customer_id], "08:00")
    assert "Pasila" in text and "Nieminen" not in text and "avain" not in text


# --- Through the web interface -----------------------------------------------------------------

from app import create_app  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "today", lambda: MONDAY)
    monkeypatch.setattr(offering, "current_time", lambda: NOW)
    app = create_app(tmp_path / "web.sqlite3")
    app.config["TESTING"] = True
    client = app.test_client()
    client.post("/absence", data={"cleaner_id": SARA})
    return client


def web_visit_id(client, customer_name):
    con = db.connect(client.application.config["DB_PATH"])
    try:
        return visit_of(con, customer_name).id
    finally:
        con.close()


def web_offer_id(client, customer_name, cleaner_id):
    con = db.connect(client.application.config["DB_PATH"])
    try:
        return offer_id(con, customer_name, cleaner_id)
    finally:
        con.close()


def test_offer_flow_through_the_web(client):
    nieminen = web_visit_id(client, "Nieminen")
    assert "Lähetä tarjous" in client.get(f"/visit/{nieminen}").get_data(as_text=True)
    page = client.post(f"/visit/{nieminen}/offer", follow_redirects=True).get_data(as_text=True)
    assert "Tarjous lähetetty (Jari H.)." in page and "Uusi käyntitarjous" in page

    phone = client.get(f"/cleaner/{JARI}").get_data(as_text=True)
    assert "Pasila" in phone and "Nieminen" not in phone  # no customer name before accepting
    client.post(f"/offer/{web_offer_id(client, 'Nieminen', JARI)}/decline")
    page = client.get(f"/visit/{nieminen}").get_data(as_text=True)
    assert "Mikko T." in page and "Noora P." in page and "kierros 2" in page

    done = client.post(f"/offer/{web_offer_id(client, 'Nieminen', NOORA)}/accept").get_data(as_text=True)
    assert "Noora P. hyväksyi tarjouksen" in done
    assert "Avain on poissa olevalla vakiosiivoojalla" in done and "Viestiluonnos asiakkaalle" in done
    assert "Nieminen" in client.get(f"/cleaner/{NOORA}").get_data(as_text=True)  # now visible to her

    late = client.post(f"/offer/{web_offer_id(client, 'Nieminen', MIKKO)}/accept", follow_redirects=True)
    assert "Käynti ehdittiin jo antaa toiselle" in late.get_data(as_text=True)
    assert "Hyväksyi tarjouksen" in client.get("/").get_data(as_text=True)


def test_nobody_accepts_and_visit_returns_to_supervisor(client):
    salo = web_visit_id(client, "Salo")
    client.post(f"/visit/{salo}/offer")
    page = client.post(f"/visit/{salo}/end-answer-time", follow_redirects=True).get_data(as_text=True)
    assert "Kukaan ei ottanut käyntiä" in page and "Siirrä toiseen päivään" in page
    assert "Kukaan ei ottanut tarjousta" in client.get("/").get_data(as_text=True)
    again = client.post(f"/visit/{salo}/offer", follow_redirects=True).get_data(as_text=True)
    assert "Tarjousta ei voi lähettää" in again
    late = client.post(f"/offer/{web_offer_id(client, 'Salo', MIKKO)}/accept", follow_redirects=True)
    assert "Vastausaika ehti päättyä" in late.get_data(as_text=True)


def test_accepting_an_offer_that_no_longer_fits_shows_why(client):
    nieminen, salo = web_visit_id(client, "Nieminen"), web_visit_id(client, "Salo")
    client.post(f"/visit/{nieminen}/offer")
    client.post(f"/offer/{web_offer_id(client, 'Nieminen', JARI)}/decline")
    client.post(f"/visit/{salo}/assign", data={"cleaner_id": MIKKO})
    page = client.post(f"/offer/{web_offer_id(client, 'Nieminen', MIKKO)}/accept", follow_redirects=True)
    assert "Käynti ei enää sovi päivääsi" in page.get_data(as_text=True)
    declined_twice = client.post(f"/offer/{web_offer_id(client, 'Nieminen', JARI)}/decline", follow_redirects=True)
    assert "Tarjous ei ole enää voimassa" in declined_twice.get_data(as_text=True)
