"""The public demo: every visitor gets an own copy, and the shared demo day stays untouched."""
import os
import time
from datetime import date

import pytest

import db
from app import MAX_VISITOR_DBS, create_app

MONDAY = date(2026, 11, 30)
SICK_DAY = {"cleaner_id": 1, "start_date": "2026-11-30", "end_date": "2026-11-30"}


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "today", lambda: MONDAY)
    app = create_app(tmp_path / "demo.sqlite3", per_visitor=True, visitor_dir=tmp_path / "visitors")
    app.config["TESTING"] = True
    return app


def needing_action(client):
    page = client.get("/").get_data(as_text=True)
    return page.split("Vaativat toimenpiteitä (")[1].split(")")[0]


def visitor_files(app):
    folder = app.config["VISITOR_DIR"]
    return sorted(folder.glob("*")) if folder.exists() else []


def test_visitors_do_not_see_each_others_changes(app):
    first, second = app.test_client(), app.test_client()
    first.post("/absence", data=SICK_DAY)
    assert needing_action(first) == "4"
    assert needing_action(second) == "1"


def test_reset_restores_only_own_copy(app):
    first, second = app.test_client(), app.test_client()
    first.post("/absence", data=SICK_DAY)
    second.post("/absence", data=SICK_DAY)
    first.post("/reset")
    assert needing_action(first) == "1"
    assert needing_action(second) == "4"


def test_shared_demo_day_is_never_changed(app):
    client = app.test_client()
    client.get("/")
    client.post("/absence", data=SICK_DAY)
    con = db.connect(app.config["DB_PATH"])
    try:
        assert con.execute("SELECT COUNT(*) FROM absences").fetchone()[0] == 0
    finally:
        con.close()


def test_reading_does_not_create_copies(app):
    client = app.test_client()
    for _ in range(3):
        client.get("/")
    assert visitor_files(app) == []


def test_tampered_visitor_id_cannot_choose_the_file(app):
    client = app.test_client()
    with client.session_transaction() as s:
        s["demo_id"] = "../../outside"
    client.post("/absence", data=SICK_DAY)
    files = visitor_files(app)
    assert len(files) == 1 and files[0].parent == app.config["VISITOR_DIR"]
    assert not (app.config["VISITOR_DIR"].parent.parent / "outside.sqlite3").exists()


def test_old_and_extra_copies_are_removed(app):
    folder = app.config["VISITOR_DIR"]
    folder.mkdir()
    old = folder / ("demo-" + "0" * 32 + ".sqlite3")
    old.write_bytes(b"")
    three_days_ago = time.time() - 3 * 24 * 60 * 60
    os.utime(old, (three_days_ago, three_days_ago))
    for i in range(MAX_VISITOR_DBS + 5):
        (folder / f"demo-{i:032x}.sqlite3").write_bytes(b"")
    app.test_client().post("/absence", data=SICK_DAY)
    files = visitor_files(app)
    assert not old.exists()
    assert len(files) <= MAX_VISITOR_DBS


def test_demo_moves_to_a_new_day(app, monkeypatch):
    client = app.test_client()
    client.post("/absence", data=SICK_DAY)
    assert needing_action(client) == "4"
    monkeypatch.setattr(db, "today", lambda: date(2026, 12, 1))
    page = client.get("/").get_data(as_text=True)
    assert "01.12.2026" in page and "Vaativat toimenpiteitä (1)" in page


def test_old_changes_in_shared_day_are_cleared(app):
    client = app.test_client()
    client.get("/")
    con = db.connect(app.config["DB_PATH"])  # a change saved before visitors had own copies
    con.execute("INSERT INTO absences (cleaner_id, start_date, end_date, created_at) "
                "VALUES (1, '2026-11-30', '2026-11-30', '2026-11-30 07:00')")
    con.commit()
    con.close()
    assert needing_action(client) == "1"


def test_database_with_an_older_schema_is_rebuilt(app):
    client = app.test_client()
    client.get("/")
    con = db.connect(app.config["DB_PATH"])  # e.g. the shared demo day left by the previous version
    con.execute("DROP TABLE offers")
    con.execute("PRAGMA user_version = 1")
    con.commit()
    con.close()
    assert needing_action(client) == "1"
    con = db.connect(app.config["DB_PATH"])
    try:
        assert db.schema_version(con) == db.SCHEMA_VERSION
        assert con.execute("SELECT COUNT(*) FROM offers").fetchone()[0] == 0
    finally:
        con.close()


def test_offers_are_made_in_the_visitors_own_copy(app):
    client = app.test_client()
    client.get("/")
    client.post("/absence", data=SICK_DAY)
    client.post("/visit/2/offer")  # Nieminen
    con = db.connect(app.config["DB_PATH"])
    try:
        assert con.execute("SELECT COUNT(*) FROM offers").fetchone()[0] == 0
    finally:
        con.close()
    assert "Tarjous odottaa vastausta" in client.get("/visit/2").get_data(as_text=True)
    assert "Tarjous odottaa vastausta" not in app.test_client().get("/visit/2").get_data(as_text=True)
