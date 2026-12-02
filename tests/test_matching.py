"""Rules are tested against the same fictional scenario that the demo shows."""
from datetime import date

import pytest

import db
import repository as repo
from matching import DayContext, hard_rule_violations, suggest, warnings_for
from models import Cleaner, Customer, Visit
from seed import demo_day

MONDAY = date(2026, 11, 30)
SARA = 1


@pytest.fixture
def con(tmp_path):
    path = tmp_path / "test.sqlite3"
    db.init_db(path, MONDAY)
    connection = db.connect(path)
    yield connection
    connection.close()


def sick_day(con):
    repo.register_absence(con, SARA, MONDAY.isoformat(), MONDAY.isoformat())
    return repo.load_day(con, MONDAY.isoformat())


def visit_of(ctx, customer_name):
    return next(v for v in ctx.visits if ctx.customers[v.customer_id].name == customer_name)


def names(items):
    return [item.cleaner.name for item in items]


def test_familiar_cleaner_is_suggested_first(con):
    ctx = sick_day(con)
    suggestions, _ = suggest(visit_of(ctx, "Mäkinen"), ctx)
    assert names(suggestions)[0] == "Leena M."
    assert any("Tuttu koti" in text for _, text in suggestions[0].reasons)


def test_customer_block_excludes_cleaner(con):
    ctx = sick_day(con)
    _, exclusions = suggest(visit_of(ctx, "Mäkinen"), ctx)
    mikko = next(e for e in exclusions if e.cleaner.name == "Mikko T.")
    assert mikko.reasons == ["Asiakas on pyytänyt, ettei tämä siivooja tule"]


def test_key_warning_when_regular_cleaner_is_absent(con):
    ctx = sick_day(con)
    assert warnings_for(visit_of(ctx, "Nieminen"), ctx)
    assert not warnings_for(visit_of(ctx, "Mäkinen"), ctx)


def test_daily_limit_excludes_cleaner(con):
    ctx = sick_day(con)
    _, exclusions = suggest(visit_of(ctx, "Nieminen"), ctx)
    aino = next(e for e in exclusions if e.cleaner.name == "Aino R.")
    assert len(aino.reasons) == 1 and aino.reasons[0].startswith("Ylittäisi päivän enimmäistyöajan")


def test_no_substitute_for_window_cleaning_in_pet_home(con):
    ctx = sick_day(con)
    suggestions, exclusions = suggest(visit_of(ctx, "Lindholm"), ctx)
    assert suggestions == []
    noora = next(e for e in exclusions if e.cleaner.name == "Noora P.")
    assert noora.reasons == ["Ei työskentele lemmikkikodeissa"]


def test_unassigned_visit_gets_suggestions_in_normal_flow(con):
    ctx = repo.load_day(con, MONDAY.isoformat())
    salo = visit_of(ctx, "Salo")
    assert salo.cleaner_id is None and salo in repo.visits_needing_action(ctx)
    suggestions, _ = suggest(salo, ctx)
    assert names(suggestions) == ["Mikko T."]
    assert any("englanti" in text for _, text in suggestions[0].reasons)


def test_assignment_is_logged_and_changes_availability(con):
    ctx = sick_day(con)
    repo.assign(con, visit_of(ctx, "Salo"), 4, "testi")
    ctx = repo.load_day(con, MONDAY.isoformat())
    suggestions, _ = suggest(visit_of(ctx, "Nieminen"), ctx)
    assert "Mikko T." not in names(suggestions)
    assert repo.decision_log(con)[0]["new_cleaner"] == "Mikko T."


def _tiny_context(first_end, second_start):
    cleaner = Cleaner(1, "A", "X", 480, False, frozenset({"home_cleaning"}), frozenset({"fi"}))
    customers = {1: Customer(1, "C1", "X", "none", "fi", "door_code", None),
                 2: Customer(2, "C2", "Y", "none", "fi", "door_code", None)}
    booked = Visit(1, 1, 1, "2026-11-30", first_end - 60, 60, "home_cleaning", "planned")
    target = Visit(2, 2, None, "2026-11-30", second_start, 60, "home_cleaning", "planned")
    travel = {("X", "X"): 10, ("Y", "Y"): 10, ("X", "Y"): 15, ("Y", "X"): 15}
    ctx = DayContext({1: cleaner}, customers, [booked, target], set(), {}, travel)
    return target, cleaner, ctx


def test_travel_time_boundary():
    target, cleaner, ctx = _tiny_context(600, 615)   # ends 10:00, next starts 10:15, travel 15 min
    assert hard_rule_violations(target, cleaner, ctx) == []
    target, cleaner, ctx = _tiny_context(600, 614)
    assert hard_rule_violations(target, cleaner, ctx)


def test_overlapping_visit_is_rejected():
    target, cleaner, ctx = _tiny_context(600, 570)   # booked 9:00-10:00, target 9:30-10:30
    assert hard_rule_violations(target, cleaner, ctx)[0].startswith("Ei ehdi")


def _limit_context(limit):
    cleaner = Cleaner(1, "A", "X", limit, False, frozenset({"home_cleaning"}), frozenset({"fi"}))
    customers = {1: Customer(1, "C", "X", "none", "fi", "door_code", None)}
    booked = Visit(1, 1, 1, "2026-11-30", 480, 60, "home_cleaning", "planned")
    target = Visit(2, 1, None, "2026-11-30", 600, 60, "home_cleaning", "planned")
    ctx = DayContext({1: cleaner}, customers, [booked, target], set(), {}, {("X", "X"): 10})
    return target, cleaner, ctx


def test_daily_limit_counts_travel_between_visits():
    # Two 60 min visits and 10 min travel between them: 130 min of working time.
    assert hard_rule_violations(*_limit_context(130)) == []
    assert hard_rule_violations(*_limit_context(129)) == [
        "Ylittäisi päivän enimmäistyöajan (2 h 10 min siirtymineen / 2 h 9 min)"]


def test_trip_from_home_to_first_visit_is_not_working_time():
    cleaner = Cleaner(1, "A", "Home", 60, False, frozenset({"home_cleaning"}), frozenset({"fi"}))
    customers = {1: Customer(1, "C", "X", "none", "fi", "door_code", None)}
    target = Visit(1, 1, None, "2026-11-30", 600, 60, "home_cleaning", "planned")
    ctx = DayContext({1: cleaner}, customers, [target], set(), {}, {("Home", "X"): 30})
    assert hard_rule_violations(target, cleaner, ctx) == []


def test_key_warning_when_someone_else_than_key_holder_is_chosen():
    holder = Cleaner(1, "Avaimen haltija", "X", 480, False, frozenset({"home_cleaning"}), frozenset({"fi"}))
    other = Cleaner(2, "Toinen", "X", 480, False, frozenset({"home_cleaning"}), frozenset({"fi"}))
    customers = {1: Customer(1, "C", "X", "none", "fi", "key_with_regular_cleaner", 1)}
    visit = Visit(1, 1, None, "2026-11-30", 600, 60, "home_cleaning", "planned")
    ctx = DayContext({1: holder, 2: other}, customers, [visit], set(), {}, {("X", "X"): 10})
    assert warnings_for(visit, ctx, chosen=other) == [
        "Avain on vakiosiivoojalla (Avaimen haltija). Sovi avaimen luovutus ennen käyntiä."]
    assert warnings_for(visit, ctx, chosen=holder) == []


def test_absence_does_not_store_a_reason(con):
    columns = {row["name"] for row in con.execute("PRAGMA table_info(absences)")}
    assert columns == {"id", "cleaner_id", "start_date", "end_date", "created_at"}  # period only, no reason


def test_weekend_moves_demo_day_to_monday():
    assert demo_day(date(2026, 11, 29)) == MONDAY
    assert demo_day(MONDAY) == MONDAY
