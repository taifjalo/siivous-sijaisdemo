"""Reads the database into domain objects and stores supervisor decisions."""
from datetime import datetime

from db import TIMEZONE
from matching import DayContext
from models import Cleaner, Customer, Offer, Visit, to_minutes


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


def _now() -> str:
    return datetime.now(TIMEZONE).strftime("%Y-%m-%d %H:%M")


def register_absence(con, cleaner_id: int, start_date: str, end_date: str) -> None:
    con.execute("INSERT INTO absences (cleaner_id, start_date, end_date, created_at) VALUES (?, ?, ?, ?)",
                (cleaner_id, start_date, end_date, _now()))
    con.commit()


def _log(con, visit: Visit, new_cleaner_id, action: str, reason: str) -> None:
    con.execute(
        "INSERT INTO decision_log (created_at, visit_id, old_cleaner_id, new_cleaner_id, action, reason) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (_now(), visit.id, visit.cleaner_id,
         new_cleaner_id, action, reason),
    )


class AlreadyHandled(Exception):
    """The visit changed after it was read, e.g. another supervisor handled it first."""


class OfferClosed(Exception):
    """The offer is no longer open: it was answered, it expired or it was cancelled."""


def _update_if_unchanged(con, visit: Visit, set_sql: str, value) -> None:
    """Check and write in one statement, so two simultaneous decisions cannot both be saved.

    The update matches only if the visit is still planned and has the same cleaner as when it
    was read. If no row matched, someone else got there first and nothing is saved.
    """
    cur = con.execute(
        f"UPDATE visits SET {set_sql} WHERE id = ? AND status = 'planned' AND cleaner_id IS ?",
        (value, visit.id, visit.cleaner_id),
    )
    if cur.rowcount != 1:
        con.rollback()
        raise AlreadyHandled(visit.id)


def _cancel_open_offers(con, visit_id: int) -> None:
    con.execute("UPDATE offers SET status = 'cancelled' WHERE visit_id = ? AND status = 'open'", (visit_id,))


def assign(con, visit: Visit, cleaner_id: int, reason: str) -> None:
    """Supervisor chooses the cleaner directly, e.g. after agreeing on it by phone."""
    action = "assigned" if visit.cleaner_id is None else "substitute_chosen"
    _update_if_unchanged(con, visit, "cleaner_id = ?", cleaner_id)
    _cancel_open_offers(con, visit.id)
    _log(con, visit, cleaner_id, action, reason)
    con.commit()


def resolve_without_substitute(con, visit: Visit, action: str) -> None:
    status = {"rescheduled": "rescheduled", "call_customer": "no_substitute"}[action]
    reason = {"rescheduled": "Ei sopivaa sijaista, käynti siirretään toiseen päivään",
              "call_customer": "Ei sopivaa sijaista, asiakkaalle soitetaan"}[action]
    _update_if_unchanged(con, visit, "status = ?", status)
    _cancel_open_offers(con, visit.id)
    _log(con, visit, None, action, reason)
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


def decisions_for_day(con, day: str) -> list:
    """Every logged decision about the day's visits, oldest first, for the report and the CSV export."""
    return con.execute(
        "SELECT d.created_at, d.action, d.reason, d.visit_id, d.old_cleaner_id, d.new_cleaner_id, "
        "c.name AS customer, c.area, v.start_time, v.duration_min, v.service, "
        "old.name AS old_cleaner, new.name AS new_cleaner "
        "FROM decision_log d "
        "JOIN visits v ON v.id = d.visit_id JOIN customers c ON c.id = v.customer_id "
        "LEFT JOIN cleaners old ON old.id = d.old_cleaner_id "
        "LEFT JOIN cleaners new ON new.id = d.new_cleaner_id "
        "WHERE v.date = ? ORDER BY d.id", (day,)).fetchall()


def absences_for_day(con, day: str) -> list:
    """Absences covering the day: who and when it was registered ('YYYY-MM-DD HH:MM'), oldest first."""
    return con.execute(
        "SELECT cleaner_id, created_at FROM absences WHERE start_date <= ? AND end_date >= ? ORDER BY created_at, id",
        (day, day)).fetchall()


# --- Offers -------------------------------------------------------------------------------------

def _offer(row) -> Offer:
    return Offer(row["id"], row["visit_id"], row["cleaner_id"], row["round"], row["status"],
                 row["sent_at"], row["expires_at"])


def get_offer(con, offer_id: int) -> Offer | None:
    row = con.execute("SELECT * FROM offers WHERE id = ?", (offer_id,)).fetchone()
    return _offer(row) if row else None


def offers_for_visit(con, visit_id: int) -> list:
    return [_offer(r) for r in con.execute(
        "SELECT * FROM offers WHERE visit_id = ? ORDER BY round, id", (visit_id,))]


def offers_for_day(con, day: str) -> dict:
    """visit_id -> offers of that visit, for every visit of the day that has been offered."""
    result = {}
    for row in con.execute(
            "SELECT o.* FROM offers o JOIN visits v ON v.id = o.visit_id WHERE v.date = ? "
            "ORDER BY o.round, o.id", (day,)):
        result.setdefault(row["visit_id"], []).append(_offer(row))
    return result


def open_offers_of_cleaner(con, cleaner_id: int) -> list:
    return [_offer(r) for r in con.execute(
        "SELECT * FROM offers WHERE cleaner_id = ? AND status = 'open' ORDER BY expires_at, id", (cleaner_id,))]


def due_offers(con, now: str) -> list:
    """Open offers whose answer time has passed."""
    return [_offer(r) for r in con.execute(
        "SELECT * FROM offers WHERE status = 'open' AND expires_at <= ?", (now,))]


def create_offers(con, visit: Visit, cleaner_ids: list, round_no: int, sent_at: str, expires_at: str,
                  reason: str) -> None:
    con.executemany(
        "INSERT INTO offers (visit_id, cleaner_id, round, sent_at, expires_at) VALUES (?, ?, ?, ?, ?)",
        [(visit.id, cleaner_id, round_no, sent_at, expires_at) for cleaner_id in cleaner_ids])
    _log(con, visit, None, "offered", reason)


def close_offer(con, offer: Offer, status: str) -> None:
    """Mark an open offer declined, expired or cancelled. Raises OfferClosed if it was not open."""
    cur = con.execute("UPDATE offers SET status = ? WHERE id = ? AND status = 'open'", (status, offer.id))
    if cur.rowcount != 1:
        con.rollback()
        raise OfferClosed(offer.id)


def accept_offer(con, offer: Offer, visit: Visit, reason: str) -> None:
    """Give the visit to the cleaner who accepted. Only the first acceptance can succeed.

    Both updates are conditional and in one transaction: the offer must still be open and the
    visit must still be in the state it was read in. Otherwise nothing is saved.
    """
    cur = con.execute("UPDATE offers SET status = 'accepted' WHERE id = ? AND status = 'open'", (offer.id,))
    if cur.rowcount != 1:
        con.rollback()
        raise OfferClosed(offer.id)
    _update_if_unchanged(con, visit, "cleaner_id = ?", offer.cleaner_id)
    _cancel_open_offers(con, visit.id)
    _log(con, visit, offer.cleaner_id, "offer_accepted", reason)
    con.commit()
