"""Day report: what the absences changed and how the extra work was shared. Read-only.

The functions work on rows that repository.py has already read, so they need no database.
"""
import csv
import io
from dataclasses import dataclass
from datetime import datetime

from models import ACTION_LABELS, SERVICE_LABELS, to_hhmm, to_minutes

FINAL_ACTIONS = ("substitute_chosen", "offer_accepted", "assigned", "rescheduled", "call_customer")
NEW_CLEANER_ACTIONS = ("substitute_chosen", "offer_accepted", "assigned")
TIME_FORMAT = "%Y-%m-%d %H:%M"


@dataclass
class ExtraWork:
    """One cleaner's extra visits of the day. Supports fair sharing and the duty to offer
    additional work to part-time employees first (Employment Contracts Act 2:5)."""
    name: str
    offered: int = 0
    accepted: int = 0
    declined: int = 0
    expired: int = 0
    chosen: int = 0          # chosen directly by the supervisor
    minutes: int = 0         # duration of the extra visits taken


@dataclass
class DayReport:
    visits: int
    outcomes: list           # (label, count) of final decisions
    still_open: int          # visits that still need action
    absent_open: int         # of those, visits of absent cleaners
    handling_minutes: int | None
    extra_work: list


def changed_visit_ids(decisions) -> set:
    """Visits that got a new cleaner today."""
    return {d["visit_id"] for d in decisions if d["action"] in NEW_CLEANER_ACTIONS}


def _minutes_between(start: str, end: str) -> int:
    delta = datetime.strptime(end, TIME_FORMAT) - datetime.strptime(start, TIME_FORMAT)
    return max(0, int(delta.total_seconds() // 60))


def handling_minutes(decisions, absence_times, absent_open: int) -> int | None:
    """Minutes from the first absence registration until every visit of the absent cleaners was
    handled. None while visits are still open or if no absence was registered."""
    if not absence_times or absent_open:
        return None
    handled = [d["created_at"] for d in decisions
               if d["action"] in FINAL_ACTIONS and d["old_cleaner_id"] is not None]
    if not handled:
        return None
    return _minutes_between(absence_times[0], max(handled))


def extra_work(ctx, decisions, offers_by_visit) -> list:
    rows = {}

    def row(cleaner_id):
        return rows.setdefault(cleaner_id, ExtraWork(ctx.cleaners[cleaner_id].name))

    for offers in offers_by_visit.values():
        for offer in offers:
            r = row(offer.cleaner_id)
            r.offered += 1
            if offer.status in ("accepted", "declined", "expired"):
                setattr(r, offer.status, getattr(r, offer.status) + 1)
    for d in decisions:
        if d["action"] in NEW_CLEANER_ACTIONS:
            r = row(d["new_cleaner_id"])
            r.minutes += d["duration_min"]
            if d["action"] != "offer_accepted":
                r.chosen += 1
    return sorted(rows.values(), key=lambda r: r.name)


def build(ctx, decisions, offers_by_visit, absence_times, needing_action) -> DayReport:
    counts = {}
    for d in decisions:
        if d["action"] in FINAL_ACTIONS:
            counts[d["action"]] = counts.get(d["action"], 0) + 1
    outcomes = [(ACTION_LABELS[a], counts.get(a, 0)) for a in FINAL_ACTIONS]
    absent_open = sum(1 for v in needing_action if v.cleaner_id is not None)
    return DayReport(
        visits=len(ctx.visits), outcomes=outcomes, still_open=len(needing_action), absent_open=absent_open,
        handling_minutes=handling_minutes(decisions, absence_times, absent_open),
        extra_work=extra_work(ctx, decisions, offers_by_visit),
    )


# --- CSV export ---------------------------------------------------------------------------------

CSV_HEADER = ["Kirjattu", "Asiakas", "Alue", "Käynti", "Palvelu", "Toimenpide",
              "Aiempi siivooja", "Uusi siivooja", "Peruste"]


def safe_cell(value) -> str:
    """Text for one CSV cell. A value starting with = + - or @ is prefixed with an apostrophe,
    so a spreadsheet shows it as text instead of running it as a formula."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def decisions_csv(decisions) -> str:
    """Decisions as CSV for a spreadsheet or payroll: semicolon separated, with a byte order mark,
    so Excel with Finnish settings opens it in columns and shows ä and ö correctly."""
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    writer.writerow(CSV_HEADER)
    for d in decisions:
        start = to_minutes(d["start_time"])
        writer.writerow([safe_cell(v) for v in (
            d["created_at"], d["customer"], d["area"],
            f"{to_hhmm(start)}–{to_hhmm(start + d['duration_min'])}", SERVICE_LABELS[d["service"]],
            ACTION_LABELS[d["action"]], d["old_cleaner"], d["new_cleaner"], d["reason"],
        )])
    return "﻿" + out.getvalue()
