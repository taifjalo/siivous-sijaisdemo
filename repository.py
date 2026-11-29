"""Reads the database into domain objects and stores supervisor decisions."""
from datetime import datetime

from db import TIMEZONE
from matching import DayContext
from models import Cleaner, Customer, Visit, to_minutes


def _visit(row) -> Visit:
    return Visit(row["id"], row["customer_id"], row["cleaner_id"], row["date"],
                 to_minutes(row["start_time"]), row["duration_min"], row["service"], row["status"])


def load_cleaners(con) -> dict:
    skills, languages = {}, {}
    for row in con.execute("SELECT cleaner_id, skill FROM cleaner_skills"):
        skills.setdefault(row["cleaner_id"], set()).add(row["skill"])
    for row in con.execute("SELECT cleaner_id, language FROM cleaner_languages"):
        languages.setdefault(row["cleaner_id"], set()).add(row["language"])
    return {
        row["id"]: Cleaner(row["id"], row["name"], row["area"], row["max_minutes_per_day"],
                           bool(row["no_pet_homes"]),
                           frozenset(skills.get(row["id"], ())), frozenset(languages.get(row["id"], ())))
        for row in con.execute("SELECT * FROM cleaners ORDER BY name")
    }


def load_customers(con) -> dict:
    blocks = {}
    for row in con.execute("SELECT customer_id, cleaner_id FROM customer_blocks"):
        blocks.setdefault(row["customer_id"], set()).add(row["cleaner_id"])
    return {
        row["id"]: Customer(row["id"], row["name"], row["area"], row["pets"], row["language"],
                            row["access"], row["regular_cleaner_id"], frozenset(blocks.get(row["id"], ())))
        for row in con.execute("SELECT * FROM customers")
    }


def load_day(con, day: str) -> DayContext:
    visits = [_visit(r) for r in con.execute(
        "SELECT * FROM visits WHERE date = ? ORDER BY start_time", (day,))]
    absent = {r["cleaner_id"] for r in con.execute(
        "SELECT cleaner_id FROM absences WHERE start_date <= ? AND end_date >= ?", (day, day))}
    familiarity = {(r["customer_id"], r["cleaner_id"]): r["n"] for r in con.execute(
        "SELECT customer_id, cleaner_id, COUNT(*) AS n FROM visits "
        "WHERE status = 'done' AND cleaner_id IS NOT NULL GROUP BY customer_id, cleaner_id")}
    travel = {(r["area_a"], r["area_b"]): r["minutes"] for r in con.execute("SELECT * FROM area_travel")}
    return DayContext(load_cleaners(con), load_customers(con), visits, absent, familiarity, travel)


def get_visit(con, visit_id: int) -> Visit | None:
    row = con.execute("SELECT * FROM visits WHERE id = ?", (visit_id,)).fetchone()
    return _visit(row) if row else None


def visits_needing_action(ctx: DayContext) -> list:
    """Planned visits that are unassigned or belong to an absent cleaner."""
    return [v for v in ctx.visits
            if v.status == "planned" and (v.cleaner_id is None or v.cleaner_id in ctx.absent_ids)]


def register_absence(con, cleaner_id: int, start_date: str, end_date: str) -> None:
    con.execute("INSERT INTO absences (cleaner_id, start_date, end_date) VALUES (?, ?, ?)",
                (cleaner_id, start_date, end_date))
    con.commit()


def _log(con, visit: Visit, new_cleaner_id, action: str, reason: str) -> None:
    con.execute(
        "INSERT INTO decision_log (created_at, visit_id, old_cleaner_id, new_cleaner_id, action, reason) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (datetime.now(TIMEZONE).strftime("%Y-%m-%d %H:%M"), visit.id, visit.cleaner_id,
         new_cleaner_id, action, reason),
    )


def assign(con, visit: Visit, cleaner_id: int, reason: str) -> None:
    action = "assigned" if visit.cleaner_id is None else "substitute_chosen"
    _log(con, visit, cleaner_id, action, reason)
    con.execute("UPDATE visits SET cleaner_id = ? WHERE id = ?", (cleaner_id, visit.id))
    con.commit()


def resolve_without_substitute(con, visit: Visit, action: str) -> None:
    status = {"rescheduled": "rescheduled", "call_customer": "no_substitute"}[action]
    reason = {"rescheduled": "Ei sopivaa sijaista, käynti siirretään toiseen päivään",
              "call_customer": "Ei sopivaa sijaista, asiakkaalle soitetaan"}[action]
    _log(con, visit, None, action, reason)
    con.execute("UPDATE visits SET status = ? WHERE id = ?", (status, visit.id))
    con.commit()


def decision_log(con, limit: int = 20) -> list:
    return con.execute(
        "SELECT d.created_at, d.action, d.reason, c.name AS customer, "
        "old.name AS old_cleaner, new.name AS new_cleaner "
        "FROM decision_log d "
        "JOIN visits v ON v.id = d.visit_id JOIN customers c ON c.id = v.customer_id "
        "LEFT JOIN cleaners old ON old.id = d.old_cleaner_id "
        "LEFT JOIN cleaners new ON new.id = d.new_cleaner_id "
        "ORDER BY d.id DESC LIMIT ?", (limit,)).fetchall()
