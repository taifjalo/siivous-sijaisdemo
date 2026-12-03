"""Flask web app: day view, absence registration, substitute selection and the day report."""
import os
import re
import secrets
import time
from datetime import date
from pathlib import Path

from flask import Flask, Response, abort, flash, redirect, render_template, request, session, url_for

import db
import offering
import reporting
import repository as repo
import timeline
from matching import hard_rule_violations, suggest, warnings_for
from messages import confirmation_message, no_substitute_message, offer_message, substitute_message
from models import (
    ACCESS_LABELS, LANGUAGE_LABELS, OFFER_STATUS_LABELS, PET_LABELS, SERVICE_LABELS,
    format_duration, to_hhmm,
)
from seed import demo_day


def iso_date(value):
    """Return the date as 'YYYY-MM-DD', or None if the value is not a valid date."""
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        return None


# Every visitor of the public demo gets an own copy of the database, so visitors do not disturb each other.
VISITOR_ID = re.compile(r"[0-9a-f]{32}")
MAX_VISITOR_DBS = 200                  # keeps disk use small on a public demo
VISITOR_DB_MAX_AGE = 2 * 24 * 60 * 60  # seconds


ALREADY_HANDLED = "Käynti on jo käsitelty."
DONE_TEMPLATE = "done.html"


def create_app(db_path=None, per_visitor=None, visitor_dir=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "demo-only-key")
    app.config["DB_PATH"] = db_path or db.DEFAULT_PATH  # shared demo day; visitors never write to it
    app.config["PER_VISITOR"] = (db_path is None) if per_visitor is None else per_visitor
    app.config["VISITOR_DIR"] = Path(visitor_dir or db.BASE_DIR / "visitor_dbs")
    app.jinja_env.globals.update(
        to_hhmm=to_hhmm, format_duration=format_duration, SERVICE=SERVICE_LABELS,
        LANGUAGE=LANGUAGE_LABELS, PETS=PET_LABELS, ACCESS=ACCESS_LABELS, OFFER_STATUS=OFFER_STATUS_LABELS,
    )

    def current_day() -> str:
        return demo_day(db.today()).isoformat()

    def ensure_current(path, must_be_unchanged=False):
        """Create the demo data if the database is missing, has an older schema, does not contain
        today's demo day, or (for the shared demo day) contains changes made before visitors got
        their own copies."""
        if os.path.exists(path):
            con = db.connect(path)
            try:
                if db.schema_version(con) == db.SCHEMA_VERSION:
                    current = con.execute("SELECT COUNT(*) FROM visits WHERE date = ?", (current_day(),)).fetchone()[0]
                    changed = must_be_unchanged and con.execute(
                        "SELECT (SELECT COUNT(*) FROM absences) + (SELECT COUNT(*) FROM decision_log)"
                        " + (SELECT COUNT(*) FROM offers)").fetchone()[0]
                    if current and not changed:
                        return
            finally:
                con.close()
        db.init_db(path)

    def remove_old_visitor_dbs(folder):
        """Delete copies older than two days, and the oldest ones if there are too many."""
        files = []
        for f in folder.glob("demo-*.sqlite3"):
            try:
                files.append((f.stat().st_mtime, f))
            except FileNotFoundError:
                pass
        files.sort()
        too_old = time.time() - VISITOR_DB_MAX_AGE
        for i, (modified, f) in enumerate(files):
            if modified < too_old or len(files) - i >= MAX_VISITOR_DBS:
                f.unlink(missing_ok=True)

    def visitor_db(create):
        """This visitor's own database, or None if the visitor has not changed anything yet."""
        visitor_id = session.get("demo_id")
        if not (isinstance(visitor_id, str) and VISITOR_ID.fullmatch(visitor_id)):
            if not create:
                return None
            visitor_id = secrets.token_hex(16)
            session["demo_id"] = visitor_id
        folder = app.config["VISITOR_DIR"]
        path = folder / f"demo-{visitor_id}.sqlite3"
        if not path.exists():
            if not create:
                return None
            folder.mkdir(parents=True, exist_ok=True)
            remove_old_visitor_dbs(folder)
        return path

    def open_db(write=False):
        """Open the visitor's database. The first change creates the visitor's own copy of the demo."""
        own = visitor_db(create=write) if app.config["PER_VISITOR"] else None
        if own:
            ensure_current(own)
            return db.connect(own)
        path = app.config["DB_PATH"]
        ensure_current(path, must_be_unchanged=app.config["PER_VISITOR"])
        return db.connect(path)

    @app.get("/")
    def index():
        day = current_day()
        con = open_db()
        try:
            offering.expire_due(con)
            ctx = repo.load_day(con, day)
            needing_action = repo.visits_needing_action(ctx)
            changed = reporting.changed_visit_ids(repo.decisions_for_day(con, day))
            schedules = [(c, ctx.schedule_of(c.id)) for c in ctx.cleaners.values()]
            return render_template(
                "index.html", day=date.fromisoformat(day), ctx=ctx, schedules=schedules,
                needing_action=needing_action, log=repo.decision_log(con),
                offers=repo.offers_for_day(con, day),
                timeline=timeline.rows(ctx, needing_action, changed), hours=timeline.hour_marks(),
            )
        finally:
            con.close()

    @app.post("/absence")
    def add_absence():
        day = current_day()
        start_raw = request.form.get("start_date") or day
        start, end = iso_date(start_raw), iso_date(request.form.get("end_date") or start_raw)
        con = open_db(write=True)
        try:
            cleaner_id = request.form.get("cleaner_id", type=int)
            if cleaner_id not in repo.load_cleaners(con):
                flash("Valitse siivooja.", "error")
            elif start is None or end is None:
                flash("Tarkista päivämäärät.", "error")
            elif end < start:
                flash("Poissaolon loppupäivä ei voi olla ennen alkupäivää.", "error")
            else:
                repo.register_absence(con, cleaner_id, start, end)
                flash("Poissaolo kirjattu. Alla näkyvät käynnit, jotka tarvitsevat sijaisen.", "ok")
        finally:
            con.close()
        return redirect(url_for("index"))

    @app.get("/visit/<int:visit_id>")
    def visit_page(visit_id):
        con = open_db()
        try:
            offering.expire_due(con)
            visit = repo.get_visit(con, visit_id) or abort(404)
            ctx = repo.load_day(con, visit.date)
            customer = ctx.customers[visit.customer_id]
            suggestions, exclusions = suggest(visit, ctx)
            offers = repo.offers_for_visit(con, visit.id)
            open_offers = [o for o in offers if o.status == "open"]
            return render_template(
                "visit.html", visit=visit, ctx=ctx, customer=customer,
                suggestions=suggestions, exclusions=exclusions, warnings=warnings_for(visit, ctx),
                needs_action=visit in repo.visits_needing_action(ctx),
                offers=offers, open_offers=open_offers, can_offer=offering.can_start(con, visit, ctx),
                second_round_size=offering.ROUND_SIZES[2],
                response_minutes=offering.RESPONSE_MINUTES, answer_time=offering.answer_time,
                offer_text=offer_message(visit, customer, offering.answer_time(open_offers[0])) if open_offers else None,
            )
        finally:
            con.close()

    def customer_message(visit, cleaner, ctx):
        """Draft for the customer; `visit` is the visit as it was before the new cleaner was saved."""
        customer = ctx.customers[visit.customer_id]
        if visit.cleaner_id is None:
            return confirmation_message(visit, cleaner)
        return substitute_message(visit, cleaner, visit.cleaner_id == customer.regular_cleaner_id,
                                  ctx.familiarity.get((customer.id, cleaner.id), 0))

    @app.post("/visit/<int:visit_id>/assign")
    def assign_visit(visit_id):
        con = open_db(write=True)
        try:
            visit = repo.get_visit(con, visit_id) or abort(404)
            ctx = repo.load_day(con, visit.date)
            # A refreshed or repeated form must not save the same decision twice.
            if visit not in repo.visits_needing_action(ctx):
                flash(ALREADY_HANDLED, "warning")
                return redirect(url_for("index"))
            cleaner = ctx.cleaners.get(request.form.get("cleaner_id", type=int))
            if cleaner is None:
                abort(400)
            # Check again on the server: the schedule may have changed after the page was opened.
            violations = hard_rule_violations(visit, cleaner, ctx)
            if violations:
                flash(f"{cleaner.name} ei voi ottaa käyntiä: {'; '.join(violations)}", "error")
                return redirect(url_for("visit_page", visit_id=visit_id))
            chosen = next((s for s in suggest(visit, ctx)[0] if s.cleaner.id == cleaner.id), None)
            if chosen is None:
                abort(400)
            customer = ctx.customers[visit.customer_id]
            try:
                repo.assign(con, visit, cleaner.id, "; ".join(text for _, text in chosen.reasons))
            except repo.AlreadyHandled:
                # Another supervisor saved a decision between our read and our write.
                flash(ALREADY_HANDLED, "warning")
                return redirect(url_for("index"))
            message = customer_message(visit, cleaner, ctx)
            return render_template(DONE_TEMPLATE, visit=visit, customer=customer,
                                   title=f"{cleaner.name} hoitaa käynnin", message=message,
                                   warnings=warnings_for(visit, ctx, chosen=cleaner))
        finally:
            con.close()

    @app.post("/visit/<int:visit_id>/resolve")
    def resolve_visit(visit_id):
        action = request.form.get("action")
        if action not in ("rescheduled", "call_customer"):
            abort(400)
        con = open_db(write=True)
        try:
            visit = repo.get_visit(con, visit_id) or abort(404)
            ctx = repo.load_day(con, visit.date)
            if visit not in repo.visits_needing_action(ctx):
                flash(ALREADY_HANDLED, "warning")
                return redirect(url_for("index"))
            customer = ctx.customers[visit.customer_id]
            try:
                repo.resolve_without_substitute(con, visit, action)
            except repo.AlreadyHandled:
                flash(ALREADY_HANDLED, "warning")
                return redirect(url_for("index"))
            title = "Käynti siirretään toiseen päivään" if action == "rescheduled" else "Asiakkaalle soitetaan"
            return render_template(DONE_TEMPLATE, visit=visit, customer=customer, title=title,
                                   message=no_substitute_message(visit), warnings=[])
        finally:
            con.close()

    @app.post("/visit/<int:visit_id>/offer")
    def offer_visit(visit_id):
        con = open_db(write=True)
        try:
            visit = repo.get_visit(con, visit_id) or abort(404)
            try:
                chosen = offering.start(con, visit)
            except repo.AlreadyHandled:
                flash("Tarjousta ei voi lähettää: käynti on jo käsitelty tai tarjottu.", "warning")
            else:
                flash(f"Tarjous lähetetty ({', '.join(c.name for c in chosen)}).", "ok")
        finally:
            con.close()
        return redirect(url_for("visit_page", visit_id=visit_id))

    @app.post("/visit/<int:visit_id>/end-answer-time")
    def end_answer_time(visit_id):
        """Demo control, so that the next round can be seen without waiting."""
        con = open_db(write=True)
        try:
            offering.end_answer_time_now(con, visit_id)
        finally:
            con.close()
        flash("Demo: vastausaika päätettiin.", "ok")
        return redirect(url_for("visit_page", visit_id=visit_id))

    @app.get("/cleaner/<int:cleaner_id>")
    def cleaner_page(cleaner_id):
        """What the cleaner would see on the phone. In the demo there is no login."""
        day = current_day()
        con = open_db()
        try:
            offering.expire_due(con)
            ctx = repo.load_day(con, day)
            cleaner = ctx.cleaners.get(cleaner_id) or abort(404)
            visits = {v.id: v for v in ctx.visits}
            offers = sorted(((o, visits[o.visit_id]) for o in repo.open_offers_of_cleaner(con, cleaner_id)
                             if o.visit_id in visits), key=lambda pair: pair[1].start)
            return render_template("cleaner.html", ctx=ctx, cleaner=cleaner, offers=offers,
                                   schedule=ctx.schedule_of(cleaner_id), answer_time=offering.answer_time)
        finally:
            con.close()

    @app.post("/offer/<int:offer_id>/accept")
    def accept_offer(offer_id):
        con = open_db(write=True)
        try:
            offer = repo.get_offer(con, offer_id) or abort(404)
            back = redirect(url_for("cleaner_page", cleaner_id=offer.cleaner_id))
            try:
                visit, cleaner, ctx = offering.accept(con, offer_id)
            except repo.OfferClosed:
                status = repo.get_offer(con, offer_id).status
                flash({"cancelled": "Käynti ehdittiin jo antaa toiselle. Kiitos vastauksesta!",
                       "expired": "Vastausaika ehti päättyä."}.get(status, "Tarjous ei ole enää voimassa."), "warning")
                return back
            except repo.AlreadyHandled:
                flash("Käynti ehdittiin jo antaa toiselle. Kiitos vastauksesta!", "warning")
                return back
            except offering.NoLongerFits as e:
                flash(f"Käynti ei enää sovi päivääsi: {'; '.join(e.violations)}", "error")
                return back
            return render_template(
                DONE_TEMPLATE, visit=visit, customer=ctx.customers[visit.customer_id],
                title=f"{cleaner.name} hyväksyi tarjouksen", message=customer_message(visit, cleaner, ctx),
                warnings=warnings_for(visit, ctx, chosen=cleaner),
                note="Siivooja otti käynnin itse. Käynti on nyt hänen kalenterissaan, ja työnjohtaja näkee tämän:",
                cleaner=cleaner,
            )
        finally:
            con.close()

    @app.post("/offer/<int:offer_id>/decline")
    def decline_offer(offer_id):
        con = open_db(write=True)
        try:
            offer = repo.get_offer(con, offer_id) or abort(404)
            try:
                offering.decline(con, offer_id)
                flash("Selvä, tarjous ohitettu. Syytä ei kysytä.", "ok")
            except repo.OfferClosed:
                flash("Tarjous ei ole enää voimassa.", "warning")
        finally:
            con.close()
        return redirect(url_for("cleaner_page", cleaner_id=offer.cleaner_id))

    @app.get("/report")
    def report_page():
        day = current_day()
        con = open_db()
        try:
            offering.expire_due(con)
            ctx = repo.load_day(con, day)
            report = reporting.build(ctx, repo.decisions_for_day(con, day), repo.offers_for_day(con, day),
                                     repo.absences_for_day(con, day), repo.visits_needing_action(ctx))
            return render_template("report.html", day=date.fromisoformat(day), report=report)
        finally:
            con.close()

    @app.get("/report.csv")
    def report_csv():
        """The day's decisions for a spreadsheet or payroll. Contains customer names, so in
        production only logged-in supervisors could download it."""
        day = current_day()
        con = open_db()
        try:
            offering.expire_due(con)
            body = reporting.decisions_csv(repo.decisions_for_day(con, day))
        finally:
            con.close()
        return Response(body, mimetype="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="sijaisjako-{day}.csv"'})

    @app.post("/reset")
    def reset():
        if app.config["PER_VISITOR"]:
            own = visitor_db(create=False)
            if own:
                own.unlink(missing_ok=True)  # the visitor sees the untouched demo day again
        else:
            db.init_db(app.config["DB_PATH"])
        flash("Demo palautettiin alkutilaan.", "ok")
        return redirect(url_for("index"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run()
