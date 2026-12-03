"""Day timeline and day report: what the supervisor sees, and what is exported."""
import csv
import io
from datetime import date, datetime

import pytest

import db
import offering
import reporting
import repository as repo
import timeline
from app import create_app

MONDAY = date(2026, 11, 30)
DAY = MONDAY.isoformat()
SARA, LEENA, AINO, MIKKO, NOORA, JARI = 1, 2, 3, 4, 5, 6
NOW = datetime(2026, 11, 30, 7, 30, tzinfo=db.TIMEZONE)


@pytest.fixture
def con(tmp_path, monkeypatch):
    # Every saved absence or decision gets the next minute: 07:00, 07:01, ...
    clock = iter(f"2026-11-30 07:{minute:02d}" for minute in range(60))
    monkeypatch.setattr(repo, "_now", lambda: next(clock))
    path = tmp_path / "report.sqlite3"
    db.init_db(path, MONDAY)
    connection = db.connect(path)
    yield connection
    connection.close()


def visit_of(con, customer_name):
    ctx = repo.load_day(con, DAY)
    return next(v for v in ctx.visits if ctx.customers[v.customer_id].name == customer_name)


def offer_id(con, customer_name, cleaner_id):
    return next(o.id for o in repo.offers_for_visit(con, visit_of(con, customer_name).id) if o.cleaner_id == cleaner_id)


def handle_saras_day(con):
    """The demo flow: Mäkinen chosen directly, Nieminen offered (Jari declines, Noora accepts),
    no substitute for Lindholm."""
    repo.register_absence(con, SARA, DAY, DAY)                                          # 07:00
    repo.assign(con, visit_of(con, "Mäkinen"), LEENA, "Tuttu koti")                     # 07:01
    offering.start(con, visit_of(con, "Nieminen"), NOW)                                 # 07:02
    offering.decline(con, offer_id(con, "Nieminen", JARI), NOW)                         # 07:03
    offering.accept(con, offer_id(con, "Nieminen", NOORA), NOW)                         # 07:04
    repo.resolve_without_substitute(con, visit_of(con, "Lindholm"), "call_customer")    # 07:05


def report(con):
    ctx = repo.load_day(con, DAY)
    return reporting.build(ctx, repo.decisions_for_day(con, DAY), repo.offers_for_day(con, DAY),
                           repo.absences_for_day(con, DAY), repo.visits_needing_action(ctx))


def rows_by_name(con):
    ctx = repo.load_day(con, DAY)
    changed = reporting.changed_visit_ids(repo.decisions_for_day(con, DAY))
    rows = timeline.rows(ctx, repo.visits_needing_action(ctx), changed)
    return ctx, {(r.cleaner.name if r.cleaner else None): r for r in rows}


def kinds(ctx, row):
    return [(ctx.customers[b.visit.customer_id].name, b.kind) for b in row.blocks]


# --- Timeline -----------------------------------------------------------------------------------

def test_clock_times_map_to_the_working_day():
    assert [timeline.percent(m) for m in (8 * 60, 13 * 60, 18 * 60)] == [0, 50, 100]
    assert timeline.percent(7 * 60) == 0 and timeline.percent(19 * 60) == 100   # outside 8–18
    marks = timeline.hour_marks()
    assert marks[0] == (8, 0) and marks[-1] == (18, 100)


def test_working_time_on_the_timeline_includes_travel(con):
    _, rows = rows_by_name(con)
    # 180 + 150 + 105 min of visits, Kallio -> Pasila 12 min and Pasila -> Tapiola 25 min
    assert rows["Sara K."].worked == 472 <= 480


def test_timeline_marks_the_visits_that_need_action(con):
    repo.register_absence(con, SARA, DAY, DAY)
    ctx, rows = rows_by_name(con)
    assert rows["Sara K."].absent
    assert kinds(ctx, rows["Sara K."]) == [("Mäkinen", "needs"), ("Nieminen", "needs"), ("Lindholm", "needs")]
    assert kinds(ctx, rows[None]) == [("Salo", "needs")]          # new order without a cleaner
    first = rows["Sara K."].blocks[0]
    assert (first.left, first.width) == (0, 30)                   # 08:00–11:00 of 08–18


def test_timeline_shows_where_each_visit_went(con):
    handle_saras_day(con)
    ctx, rows = rows_by_name(con)
    assert kinds(ctx, rows["Leena M."]) == [("Mäkinen", "changed"), ("Korhonen", "normal")]
    assert kinds(ctx, rows["Noora P."]) == [("Nieminen", "changed")]
    assert kinds(ctx, rows["Sara K."]) == [("Lindholm", "moved")]
    assert rows["Leena M."].worked == 180 + 22 + 150              # travel Kallio -> Munkkiniemi


# --- Report -------------------------------------------------------------------------------------

def test_report_of_an_untouched_day(con):
    r = report(con)
    assert (r.visits, r.still_open, r.absent_open, r.handling_minutes) == (8, 1, 0, None)
    assert all(count == 0 for _, count in r.outcomes) and r.extra_work == []


def test_report_after_the_sick_day(con):
    handle_saras_day(con)
    r = report(con)
    assert dict(r.outcomes) == {"Työnjohtaja valitsi sijaisen": 1, "Siivooja otti tarjouksen": 1,
                                "Uusi tilaus jaettu": 0, "Siirretään toiseen päivään": 0,
                                "Asiakkaalle soitetaan": 1}
    assert (r.still_open, r.absent_open) == (1, 0)                # only the new order is left
    assert [tuple(a) for a in repo.absences_for_day(con, DAY)] == [(SARA, "2026-11-30 07:00")]
    assert r.handling_minutes == 5                                # 07:00 -> 07:05


def test_report_shows_how_extra_work_was_shared(con):
    handle_saras_day(con)
    work = {w.name: (w.offered, w.accepted, w.declined, w.expired, w.chosen, w.minutes)
            for w in report(con).extra_work}
    assert work == {
        "Jari H.": (1, 0, 1, 0, 0, 0),
        "Leena M.": (0, 0, 0, 0, 1, 180),
        "Mikko T.": (1, 0, 0, 0, 0, 0),         # his offer was cancelled when Noora accepted
        "Noora P.": (1, 1, 0, 0, 0, 150),
    }


def handle_two_absences(con, handle_aino=True):
    """Sara is absent from 07:00 and her visits are handled by 07:03. Aino is reported at 07:04."""
    repo.register_absence(con, SARA, DAY, DAY)                                          # 07:00
    repo.assign(con, visit_of(con, "Mäkinen"), LEENA, "Tuttu koti")                     # 07:01
    repo.assign(con, visit_of(con, "Nieminen"), MIKKO, "Vapaa")                         # 07:02
    repo.resolve_without_substitute(con, visit_of(con, "Lindholm"), "call_customer")    # 07:03
    repo.register_absence(con, AINO, DAY, DAY)                                          # 07:04
    if handle_aino:
        repo.resolve_without_substitute(con, visit_of(con, "Heikkilä"), "rescheduled")  # 07:05
        repo.resolve_without_substitute(con, visit_of(con, "Laine"), "call_customer")   # 07:06


def test_two_absences_on_the_same_day_are_measured_separately(con):
    handle_two_absences(con)
    r = report(con)
    assert [(h.name, h.minutes) for h in r.handling] == [("Sara K.", 3), ("Aino R.", 2)]
    assert r.handling_minutes == 3          # the slowest one, not 07:00 -> 07:06


def test_an_open_absence_does_not_hide_a_handled_one(con):
    handle_two_absences(con, handle_aino=False)
    r = report(con)
    assert [(h.name, h.minutes) for h in r.handling] == [("Sara K.", 3), ("Aino R.", None)]
    assert (r.handling_minutes, r.absent_open) == (None, 2)


def test_handling_time_waits_until_every_visit_of_the_absent_cleaner_is_handled(con):
    repo.register_absence(con, SARA, DAY, DAY)
    repo.assign(con, visit_of(con, "Mäkinen"), LEENA, "Tuttu koti")
    r = report(con)
    assert (r.handling_minutes, r.absent_open) == (None, 2)


# --- CSV export ---------------------------------------------------------------------------------

def test_csv_export_opens_in_a_spreadsheet(con):
    handle_saras_day(con)
    decisions = repo.decisions_for_day(con, DAY)
    text = reporting.decisions_csv(decisions)
    assert text.startswith("﻿")                              # Excel shows ä and ö correctly
    rows = list(csv.reader(io.StringIO(text[1:]), delimiter=";"))
    assert rows[0] == reporting.CSV_HEADER and len(rows) == 1 + len(decisions) == 6
    assert rows[1][1:8] == ["Mäkinen", "Kallio", "08:00–11:00", "kotisiivous",
                            "Työnjohtaja valitsi sijaisen", "Sara K.", "Leena M."]


def test_csv_cell_cannot_become_a_formula():
    assert [reporting.safe_cell(v) for v in ("=1+1", "+3", "-2", "@SUM(A1)", "Mäkinen", None)] == \
        ["'=1+1", "'+3", "'-2", "'@SUM(A1)", "Mäkinen", ""]
    # OWASP also lists a line break and full-width forms of the formula characters
    assert [reporting.safe_cell(v) for v in ("\n=1+1", "＝1+1", "＠SUM(A1)")] == ["'\n=1+1", "'＝1+1", "'＠SUM(A1)"]


# --- Web ----------------------------------------------------------------------------------------

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "today", lambda: MONDAY)
    app = create_app(tmp_path / "web.sqlite3")
    app.config["TESTING"] = True
    return app.test_client()


def web_visit_id(client, customer_name):
    con = db.connect(client.application.config["DB_PATH"])
    try:
        return con.execute("SELECT v.id FROM visits v JOIN customers c ON c.id = v.customer_id "
                           "WHERE c.name = ? AND v.date = ?", (customer_name, DAY)).fetchone()["id"]
    finally:
        con.close()


def test_day_view_timeline_links_the_visits_that_need_action(client):
    assert client.get("/").get_data(as_text=True).count('class="tl-visit needs"') == 1   # Salo
    client.post("/absence", data={"cleaner_id": SARA, "start_date": DAY, "end_date": DAY})
    page = client.get("/").get_data(as_text=True)
    assert page.count('class="tl-visit needs"') == 4
    assert f'href="/visit/{web_visit_id(client, "Mäkinen")}"' in page


def test_report_page_and_csv_download(client):
    assert "Lisäkäyntejä ei ole vielä tarjottu" in client.get("/report").get_data(as_text=True)
    client.post("/absence", data={"cleaner_id": SARA, "start_date": DAY, "end_date": DAY})
    client.post(f"/visit/{web_visit_id(client, 'Mäkinen')}/assign", data={"cleaner_id": LEENA})
    page = client.get("/report").get_data(as_text=True)
    assert "Päivän raportti · 30.11.2026" in page and "Leena M." in page

    response = client.get("/report.csv")
    assert response.mimetype == "text/csv"
    assert response.headers["Content-Disposition"] == 'attachment; filename="sijaisjako-2026-11-30.csv"'
    assert "Työnjohtaja valitsi sijaisen" in response.get_data(as_text=True)
