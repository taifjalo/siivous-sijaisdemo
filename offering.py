"""Offering a visit to cleaners: the cleaner decides whether to take the extra work.

Round 1 goes to the best suggestion only, so a familiar cleaner gets the first chance.
If it is declined or the answer time passes, round 2 goes to the next two suitable cleaners
and the first acceptance wins. If nobody accepts, the visit returns to the supervisor,
who can call a cleaner, reschedule the visit or call the customer.
"""
from datetime import datetime, timedelta

import repository as repo
from db import TIMEZONE
from matching import hard_rule_violations, score, suggest

RESPONSE_MINUTES = 30          # fixed in the demo; in production shorter when the visit is soon
ROUND_SIZES = {1: 1, 2: 2}
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


class NoLongerFits(Exception):
    """The cleaner's day changed after the offer was sent, so the visit no longer fits."""

    def __init__(self, violations):
        super().__init__("; ".join(violations))
        self.violations = violations


def current_time() -> datetime:
    return datetime.now(TIMEZONE)


def _text(moment: datetime) -> str:
    return moment.strftime(TIME_FORMAT)


def answer_time(offer) -> str:
    """'HH:MM' by which the cleaner should answer."""
    return offer.expires_at[11:16]


def can_start(con, visit, ctx) -> bool:
    """Offers can be sent once per visit, while it needs action and has suitable cleaners."""
    return (visit in repo.visits_needing_action(ctx) and not repo.offers_for_visit(con, visit.id)
            and bool(suggest(visit, ctx)[0]))


def _send_round(con, visit, ctx, round_no: int, now: datetime) -> list:
    """Offer the visit to the best cleaners not offered yet. Returns the cleaners (may be empty)."""
    already = {o.cleaner_id for o in repo.offers_for_visit(con, visit.id)}
    chosen = [s.cleaner for s in suggest(visit, ctx)[0] if s.cleaner.id not in already][:ROUND_SIZES[round_no]]
    if chosen:
        expires = now + timedelta(minutes=RESPONSE_MINUTES)
        names = ", ".join(c.name for c in chosen)
        reason = f"Tarjottu: {names} (kierros {round_no}, vastausaika klo {expires.strftime('%H:%M')})"
        repo.create_offers(con, visit, [c.id for c in chosen], round_no, _text(now), _text(expires), reason)
    return chosen


def start(con, visit, now: datetime | None = None) -> list:
    """Send round 1. Returns the cleaners who got the offer."""
    now = now or current_time()
    ctx = repo.load_day(con, visit.date)
    if not can_start(con, visit, ctx):
        raise repo.AlreadyHandled(visit.id)
    chosen = _send_round(con, visit, ctx, 1, now)
    con.commit()
    return chosen


def _next_round_if_needed(con, visit_id: int, now: datetime) -> None:
    """When no offer of the visit is open any more, send the next round or leave it to the supervisor."""
    offers = repo.offers_for_visit(con, visit_id)
    if any(o.status == "open" for o in offers):
        return
    visit = repo.get_visit(con, visit_id)
    ctx = repo.load_day(con, visit.date)
    if visit not in repo.visits_needing_action(ctx):
        return
    last_round = max(o.round for o in offers)
    if last_round < max(ROUND_SIZES):
        _send_round(con, visit, ctx, last_round + 1, now)


def expire_due(con, now: datetime | None = None) -> None:
    """Close offers whose answer time has passed and move on. Called whenever offers are shown,
    so the demo needs no background job."""
    now = now or current_time()
    due = repo.due_offers(con, _text(now))
    if not due:
        return
    for offer in due:
        con.execute("UPDATE offers SET status = 'expired' WHERE id = ? AND status = 'open'", (offer.id,))
    for visit_id in sorted({o.visit_id for o in due}):
        _next_round_if_needed(con, visit_id, now)
    con.commit()


def end_answer_time_now(con, visit_id: int, now: datetime | None = None) -> None:
    """Demo control: let the answer time of the visit's open offers pass immediately."""
    now = now or current_time()
    con.execute("UPDATE offers SET expires_at = ? WHERE visit_id = ? AND status = 'open'", (_text(now), visit_id))
    expire_due(con, now)


def decline(con, offer_id: int, now: datetime | None = None) -> None:
    """The cleaner says no. No reason is asked or stored."""
    now = now or current_time()
    expire_due(con, now)
    offer = repo.get_offer(con, offer_id)
    if offer is None:
        raise repo.OfferClosed(offer_id)
    repo.close_offer(con, offer, "declined")
    _next_round_if_needed(con, offer.visit_id, now)
    con.commit()


def accept(con, offer_id: int, now: datetime | None = None):
    """The cleaner says yes. Returns (visit as it was before, cleaner, day context).

    Raises OfferClosed if the offer is no longer open, AlreadyHandled if someone else got the
    visit first, and NoLongerFits if the cleaner's day changed after the offer was sent.
    """
    now = now or current_time()
    expire_due(con, now)
    offer = repo.get_offer(con, offer_id)
    if offer is None or offer.status != "open":
        raise repo.OfferClosed(offer_id)
    visit = repo.get_visit(con, offer.visit_id)
    ctx = repo.load_day(con, visit.date)
    cleaner = ctx.cleaners[offer.cleaner_id]
    if visit not in repo.visits_needing_action(ctx):
        _cancel(con, offer)
        raise repo.AlreadyHandled(visit.id)
    # Check again: the cleaner may have taken another visit after the offer was sent.
    violations = hard_rule_violations(visit, cleaner, ctx)
    if violations:
        _cancel(con, offer)
        _next_round_if_needed(con, visit.id, now)
        con.commit()
        raise NoLongerFits(violations)
    reasons = "; ".join(text for _, text in score(visit, cleaner, ctx).reasons)
    try:
        repo.accept_offer(con, offer, visit, f"Hyväksyi tarjouksen: {reasons}")
    except repo.AlreadyHandled:
        _cancel(con, offer)  # someone else got the visit between our read and our write
        raise
    return visit, cleaner, ctx


def _cancel(con, offer) -> None:
    """Cancel an offer that can no longer be accepted. It may already be closed by another request."""
    try:
        repo.close_offer(con, offer, "cancelled")
    except repo.OfferClosed:
        pass
    con.commit()
