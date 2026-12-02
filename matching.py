"""Substitute matching: hard rules exclude a cleaner, soft rules rank the rest.

The module has no database or web code, so the rules can be tested in isolation.
"""
from dataclasses import dataclass

from models import (
    LANGUAGE_LABELS, SERVICE_LABELS, Cleaner, Visit,
    format_duration, to_hhmm,
)

FAMILIAR_BASE = 40
FAMILIAR_PER_EXTRA_VISIT = 5
FAMILIAR_MAX_EXTRA_VISITS = 3
REGULAR_CLEANER = 50
TRAVEL_FULL_POINTS = 30
LANGUAGE_MATCH = 15
LIGHT_DAY_MAX = 10


@dataclass
class DayContext:
    """Everything the rules need to know about one day."""
    cleaners: dict          # id -> Cleaner
    customers: dict         # id -> Customer
    visits: list            # all visits of the day (any status)
    absent_ids: set         # cleaners absent on this day
    familiarity: dict       # (customer_id, cleaner_id) -> number of done visits
    travel: dict            # (area_a, area_b) -> minutes

    def travel_minutes(self, area_a: str, area_b: str) -> int:
        return self.travel[(area_a, area_b)]

    def schedule_of(self, cleaner_id: int, ignore_visit_id: int | None = None) -> list:
        return sorted(
            (v for v in self.visits
             if v.cleaner_id == cleaner_id and v.status == "planned" and v.id != ignore_visit_id),
            key=lambda v: v.start,
        )


def work_minutes(visits: list, ctx: DayContext) -> int:
    """Working time of one cleaner's day: visit durations plus travel between consecutive visits.

    Moving from one customer home to the next during the day counts as working time under the
    Finnish Working Hours Act (872/2019). The trip from home to the first visit does not.
    """
    ordered = sorted(visits, key=lambda v: v.start)
    areas = [ctx.customers[v.customer_id].area for v in ordered]
    travel = sum(ctx.travel_minutes(a, b) for a, b in zip(areas, areas[1:]))
    return sum(v.duration_min for v in ordered) + travel


@dataclass
class Suggestion:
    cleaner: Cleaner
    points: int
    reasons: list           # list of (points, text)


@dataclass
class Exclusion:
    cleaner: Cleaner
    reasons: list           # list of text


def hard_rule_violations(visit: Visit, cleaner: Cleaner, ctx: DayContext) -> list:
    """Return every reason why the cleaner cannot take the visit. Empty list means allowed."""
    customer = ctx.customers[visit.customer_id]
    reasons = []

    if cleaner.id in ctx.absent_ids:
        return ["Poissa"]
    if visit.service not in cleaner.skills:
        reasons.append(f"Ei taitoa: {SERVICE_LABELS[visit.service]}")
    if customer.pets != "none" and cleaner.no_pet_homes:
        reasons.append("Ei työskentele lemmikkikodeissa")
    if cleaner.id in customer.blocked_cleaner_ids:
        reasons.append("Asiakas on pyytänyt, ettei tämä siivooja tule")

    schedule = ctx.schedule_of(cleaner.id, ignore_visit_id=visit.id)
    for other in schedule:
        other_area = ctx.customers[other.customer_id].area
        if other.end <= visit.start:
            fits = other.end + ctx.travel_minutes(other_area, customer.area) <= visit.start
        elif visit.end <= other.start:
            fits = visit.end + ctx.travel_minutes(customer.area, other_area) <= other.start
        else:
            fits = False
        if not fits:
            other_name = ctx.customers[other.customer_id].name
            reasons.append(f"Ei ehdi: päällekkäin tai liian lähellä käyntiä klo {to_hhmm(other.start)} ({other_name})")

    total = work_minutes(schedule + [visit], ctx)
    if total > cleaner.max_minutes_per_day:
        reasons.append(
            f"Ylittäisi päivän enimmäistyöajan "
            f"({format_duration(total)} siirtymineen / {format_duration(cleaner.max_minutes_per_day)})"
        )
    return reasons


def _origin_area(visit: Visit, cleaner: Cleaner, ctx: DayContext) -> str:
    """Where the cleaner comes from: the previous visit of the day, otherwise home area."""
    earlier = [v for v in ctx.schedule_of(cleaner.id, ignore_visit_id=visit.id) if v.end <= visit.start]
    return ctx.customers[earlier[-1].customer_id].area if earlier else cleaner.area


def score(visit: Visit, cleaner: Cleaner, ctx: DayContext) -> Suggestion:
    customer = ctx.customers[visit.customer_id]
    reasons = []

    done_visits = ctx.familiarity.get((customer.id, cleaner.id), 0)
    if done_visits:
        extra = min(done_visits - 1, FAMILIAR_MAX_EXTRA_VISITS)
        times = "kerran" if done_visits == 1 else f"{done_visits} kertaa"
        reasons.append((FAMILIAR_BASE + extra * FAMILIAR_PER_EXTRA_VISIT,
                        f"Tuttu koti: siivonnut täällä {times}"))

    if customer.regular_cleaner_id == cleaner.id:
        reasons.append((REGULAR_CLEANER, "Asiakkaan vakiosiivooja"))

    travel = ctx.travel_minutes(_origin_area(visit, cleaner, ctx), customer.area)
    reasons.append((max(0, TRAVEL_FULL_POINTS - travel), f"Matka-aika noin {travel} min"))

    if customer.language != "fi" and customer.language in cleaner.languages:
        reasons.append((LANGUAGE_MATCH, f"Puhuu asiakkaan kieltä ({LANGUAGE_LABELS[customer.language]})"))

    booked = work_minutes(ctx.schedule_of(cleaner.id, ignore_visit_id=visit.id), ctx)
    free_share = max(0, cleaner.max_minutes_per_day - booked) / cleaner.max_minutes_per_day
    reasons.append((round(LIGHT_DAY_MAX * free_share), f"Päivässä varattuna {format_duration(booked) if booked else '0 h'}"))

    return Suggestion(cleaner, sum(p for p, _ in reasons), reasons)


def suggest(visit: Visit, ctx: DayContext):
    """Return (ranked suggestions, exclusions with reasons)."""
    suggestions, exclusions = [], []
    for cleaner in ctx.cleaners.values():
        if cleaner.id == visit.cleaner_id:
            continue
        violations = hard_rule_violations(visit, cleaner, ctx)
        if violations:
            exclusions.append(Exclusion(cleaner, violations))
        else:
            suggestions.append(score(visit, cleaner, ctx))
    suggestions.sort(key=lambda s: (-s.points, s.cleaner.name))
    exclusions.sort(key=lambda e: e.cleaner.name)
    return suggestions, exclusions


def warnings_for(visit: Visit, ctx: DayContext, chosen: Cleaner | None = None) -> list:
    """Practical warnings for the visit. `chosen` is the cleaner picked by the supervisor, if any."""
    customer = ctx.customers[visit.customer_id]
    warnings = []
    key_holder_id = customer.regular_cleaner_id
    if customer.access == "key_with_regular_cleaner" and key_holder_id is not None:
        if key_holder_id in ctx.absent_ids:
            warnings.append("Avain on poissa olevalla vakiosiivoojalla. Sovi avaimen luovutus "
                            "tai soita asiakkaalle ennen käyntiä.")
        elif chosen is not None and chosen.id != key_holder_id:
            warnings.append(f"Avain on vakiosiivoojalla ({ctx.cleaners[key_holder_id].name}). "
                            "Sovi avaimen luovutus ennen käyntiä.")
    return warnings
