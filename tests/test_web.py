"""End-to-end check of the main flow through the web interface."""
from datetime import date

import pytest

import db
from app import create_app

MONDAY = date(2026, 11, 30)


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "today", lambda: MONDAY)
    app = create_app(tmp_path / "web.sqlite3")
    app.config["TESTING"] = True
    return app.test_client()


def visit_id(client, customer_name):
    con = db.connect(client.application.config["DB_PATH"])
    try:
        return con.execute(
            "SELECT v.id FROM visits v JOIN customers c ON c.id = v.customer_id "
            "WHERE c.name = ? AND v.date = ?", (customer_name, MONDAY.isoformat())).fetchone()["id"]
    finally:
        con.close()


def test_sick_day_flow(client):
    page = client.get("/").get_data(as_text=True)
    assert "Sara K." in page and "Vaativat toimenpiteitä (1)" in page

    client.post("/absence", data={"cleaner_id": 1, "start_date": "2026-11-30", "end_date": "2026-11-30"})
    assert "Vaativat toimenpiteitä (4)" in client.get("/").get_data(as_text=True)

    vid = visit_id(client, "Mäkinen")
    page = client.get(f"/visit/{vid}").get_data(as_text=True)
    assert page.index("Leena M.") < page.index("Noora P.")

    done = client.post(f"/visit/{vid}/assign", data={"cleaner_id": 2}).get_data(as_text=True)
    assert "Leena M. hoitaa käynnin" in done and "estynyt" in done

    assert "Vaativat toimenpiteitä (3)" in client.get("/").get_data(as_text=True)


def test_server_rejects_invalid_choice(client):
    client.post("/absence", data={"cleaner_id": 1, "start_date": "2026-11-30", "end_date": "2026-11-30"})
    vid = visit_id(client, "Mäkinen")
    response = client.post(f"/visit/{vid}/assign", data={"cleaner_id": 4}, follow_redirects=True)
    assert "ei voi ottaa käyntiä" in response.get_data(as_text=True)


def test_no_substitute_can_be_resolved(client):
    client.post("/absence", data={"cleaner_id": 1, "start_date": "2026-11-30", "end_date": "2026-11-30"})
    vid = visit_id(client, "Lindholm")
    assert "Ei sopivaa sijaista" in client.get(f"/visit/{vid}").get_data(as_text=True)
    done = client.post(f"/visit/{vid}/resolve", data={"action": "call_customer"}).get_data(as_text=True)
    assert "Asiakkaalle soitetaan" in done


def log_rows(client):
    con = db.connect(client.application.config["DB_PATH"])
    try:
        return con.execute("SELECT COUNT(*) FROM decision_log").fetchone()[0]
    finally:
        con.close()


def test_repeated_form_does_not_save_twice(client):
    client.post("/absence", data={"cleaner_id": 1, "start_date": "2026-11-30", "end_date": "2026-11-30"})
    makinen, lindholm = visit_id(client, "Mäkinen"), visit_id(client, "Lindholm")

    client.post(f"/visit/{makinen}/assign", data={"cleaner_id": 2})
    again = client.post(f"/visit/{makinen}/assign", data={"cleaner_id": 2}, follow_redirects=True)
    assert "Käynti on jo käsitelty" in again.get_data(as_text=True)

    client.post(f"/visit/{lindholm}/resolve", data={"action": "call_customer"})
    client.post(f"/visit/{lindholm}/resolve", data={"action": "call_customer"})

    assert log_rows(client) == 2


def test_new_customer_gets_a_confirmation(client):
    assert "Uusi tilaus · ei siivoojaa" in client.get("/").get_data(as_text=True)
    done = client.post(f"/visit/{visit_id(client, 'Salo')}/assign", data={"cleaner_id": 4}).get_data(as_text=True)
    assert "Vahvistamme siivouskäyntinne" in done


def test_absence_form_rejects_invalid_date(client):
    response = client.post("/absence", data={"cleaner_id": 1, "start_date": "30.11.2026"}, follow_redirects=True)
    assert "Tarkista päivämäärät" in response.get_data(as_text=True)
    assert "Vaativat toimenpiteitä (1)" in response.get_data(as_text=True)


def test_reset_restores_initial_state(client):
    client.post("/absence", data={"cleaner_id": 1, "start_date": "2026-11-30", "end_date": "2026-11-30"})
    client.post("/reset")
    assert "Vaativat toimenpiteitä (1)" in client.get("/").get_data(as_text=True)
