"""Decisions stay consistent when two supervisors act on the same visit at the same time."""
from datetime import date

import pytest

import db
import repository as repo
from app import create_app

MONDAY = date(2026, 11, 30)
DAY = MONDAY.isoformat()
SARA, MIKKO, JARI = 1, 4, 6


@pytest.fixture
def path(tmp_path):
    path = tmp_path / "shared.sqlite3"
    db.init_db(path, MONDAY)
    return path


def nieminen(con):
    ctx = repo.load_day(con, DAY)
    return next(v for v in ctx.visits if ctx.customers[v.customer_id].name == "Nieminen")


def log_rows(con, visit_id):
    return con.execute("SELECT COUNT(*) FROM decision_log WHERE visit_id = ?", (visit_id,)).fetchone()[0]


def test_only_the_first_of_two_simultaneous_decisions_is_saved(path):
    first, second = db.connect(path), db.connect(path)  # two supervisors
    try:
        repo.register_absence(first, SARA, DAY, DAY)
        seen_by_first, seen_by_second = nieminen(first), nieminen(second)  # both open the same page
        repo.assign(first, seen_by_first, JARI, "first")
        with pytest.raises(repo.AlreadyHandled):
            repo.assign(second, seen_by_second, MIKKO, "second")
        with pytest.raises(repo.AlreadyHandled):
            repo.resolve_without_substitute(second, seen_by_second, "rescheduled")
        assert nieminen(second).cleaner_id == JARI
        assert nieminen(second).status == "planned"
        assert log_rows(second, seen_by_second.id) == 1
    finally:
        first.close()
        second.close()


def test_visit_returns_to_the_list_if_the_substitute_falls_ill_too(path):
    con = db.connect(path)
    try:
        repo.register_absence(con, SARA, DAY, DAY)
        repo.assign(con, nieminen(con), JARI, "testi")
        assert nieminen(con) not in repo.visits_needing_action(repo.load_day(con, DAY))
        repo.register_absence(con, JARI, DAY, DAY)
        assert nieminen(con) in repo.visits_needing_action(repo.load_day(con, DAY))
    finally:
        con.close()


@pytest.mark.parametrize("url, form, repo_function", [
    ("/visit/{id}/assign", {"cleaner_id": JARI}, "assign"),
    ("/visit/{id}/resolve", {"action": "rescheduled"}, "resolve_without_substitute"),
])
def test_web_shows_already_handled_when_the_write_loses(tmp_path, monkeypatch, url, form, repo_function):
    monkeypatch.setattr(db, "today", lambda: MONDAY)
    client = create_app(tmp_path / "web.sqlite3").test_client()
    client.post("/absence", data={"cleaner_id": SARA})
    con = db.connect(client.application.config["DB_PATH"])
    visit_id = nieminen(con).id
    con.close()

    def lose(*args):  # another supervisor saved first, between our read and our write
        raise repo.AlreadyHandled(visit_id)

    monkeypatch.setattr(repo, repo_function, lose)
    page = client.post(url.format(id=visit_id), data=form, follow_redirects=True)
    assert "Käynti on jo käsitelty." in page.get_data(as_text=True)
