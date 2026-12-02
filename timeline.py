"""Day timeline for the supervisor view: one row per cleaner from 08:00 to 18:00.

Positions are percentages of the working day, so the page needs no JavaScript.
The module has no database or web code, so it can be tested in isolation.
"""
from dataclasses import dataclass

from matching import DayContext, work_minutes

DAY_START = 8 * 60   # Kotova's cleaner job ads: work on weekdays between 8 and 18
DAY_END = 18 * 60
HOURS = list(range(DAY_START // 60, DAY_END // 60 + 1))
MOVED = ("rescheduled", "no_substitute")   # shown dashed, so the supervisor sees where the visit went


@dataclass
class Block:
    visit: object
    left: float      # % from the start of the day
    width: float     # % of the day
    kind: str        # "needs" = needs action, "changed" = new cleaner today, "moved", "normal"


@dataclass
class Row:
    cleaner: object  # None = row of visits without a cleaner
    blocks: list
    absent: bool
    worked: int      # visit durations + travel between visits, in minutes


def percent(minutes: int) -> float:
    """Position of a clock time on the bar, limited to the shown day."""
    clamped = min(max(minutes, DAY_START), DAY_END)
    return round((clamped - DAY_START) * 100 / (DAY_END - DAY_START), 2)


def hour_marks() -> list:
    return [(hour, percent(hour * 60)) for hour in HOURS]


def _block(visit, needing_ids, changed_ids) -> Block:
    left = percent(visit.start)
    if visit.status in MOVED:
        kind = "moved"
    elif visit.id in needing_ids:
        kind = "needs"
    else:
        kind = "changed" if visit.id in changed_ids else "normal"
    return Block(visit, left, round(percent(visit.end) - left, 2), kind)


def rows(ctx: DayContext, needing_action: list, changed_ids: set) -> list:
    """One row per cleaner, and a last row for visits that have no cleaner yet.

    Visits that were moved to another day or need a call to the customer stay in their row,
    dashed. Working time counts only planned visits."""
    needing_ids = {v.id for v in needing_action}

    def blocks(cleaner_id):
        shown = [v for v in ctx.visits if v.cleaner_id == cleaner_id and (v.status == "planned" or v.status in MOVED)]
        return [_block(v, needing_ids, changed_ids) for v in sorted(shown, key=lambda v: v.start)]

    result = [Row(c, blocks(c.id), c.id in ctx.absent_ids, work_minutes(ctx.schedule_of(c.id), ctx))
              for c in ctx.cleaners.values()]
    unassigned = blocks(None)
    if unassigned:
        result.append(Row(None, unassigned, False, 0))
    return result
