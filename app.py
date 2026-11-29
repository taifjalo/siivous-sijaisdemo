"""Flask web app: day view, absence registration and substitute selection."""
import os
from datetime import date

from flask import Flask, abort, flash, redirect, render_template, request, url_for

import db
import repository as repo
from matching import hard_rule_violations, suggest, warnings_for
from messages import confirmation_message, no_substitute_message, substitute_message
from models import (
    ACCESS_LABELS, LANGUAGE_LABELS, PET_LABELS, SERVICE_LABELS,
    format_duration, to_hhmm,
)
from seed import demo_day


def iso_date(value):
    """Return the date as 'YYYY-MM-DD', or None if the value is not a valid date."""
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError):
        return None


def create_app(db_path=None):
    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "demo-only-key")
    app.config["DB_PATH"] = db_path or db.DEFAULT_PATH
    app.jinja_env.globals.update(
        to_hhmm=to_hhmm, format_duration=format_duration, SERVICE=SERVICE_LABELS,
        LANGUAGE=LANGUAGE_LABELS, PETS=PET_LABELS, ACCESS=ACCESS_LABELS,
    )

    def current_day() -> str:
        return demo_day(db.today()).isoformat()

    def open_db():
        """Open the database and recreate the demo data if it is missing or out of date."""
        path = app.config["DB_PATH"]
        if not os.path.exists(path):
            db.init_db(path)
        con = db.connect(path)
        if con.execute("SELECT COUNT(*) FROM visits WHERE date = ?", (current_day(),)).fetchone()[0] == 0:
            con.close()
            db.init_db(path)
            con = db.connect(path)
        return con

    @app.get("/")
    def index():
        day = current_day()
        con = open_db()
        try:
            ctx = repo.load_day(con, day)
            schedules = [(c, ctx.schedule_of(c.id)) for c in ctx.cleaners.values()]
            return render_template(
                "index.html", day=date.fromisoformat(day), ctx=ctx, schedules=schedules,
                needing_action=repo.visits_needing_action(ctx), log=repo.decision_log(con),
            )
        finally:
            con.close()

    @app.post("/absence")
    def add_absence():
        day = current_day()
        start_raw = request.form.get("start_date") or day
        start, end = iso_date(start_raw), iso_date(request.form.get("end_date") or start_raw)
        con = open_db()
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
            visit = repo.get_visit(con, visit_id) or abort(404)
            ctx = repo.load_day(con, visit.date)
            suggestions, exclusions = suggest(visit, ctx)
            return render_template(
                "visit.html", visit=visit, ctx=ctx, customer=ctx.customers[visit.customer_id],
                suggestions=suggestions, exclusions=exclusions, warnings=warnings_for(visit, ctx),
                needs_action=visit in repo.visits_needing_action(ctx),
            )
        finally:
            con.close()

    @app.post("/visit/<int:visit_id>/assign")
    def assign_visit(visit_id):
        con = open_db()
        try:
            visit = repo.get_visit(con, visit_id) or abort(404)
            ctx = repo.load_day(con, visit.date)
            # A refreshed or repeated form must not save the same decision twice.
            if visit not in repo.visits_needing_action(ctx):
                flash("Käynti on jo käsitelty.", "warning")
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
            repo.assign(con, visit, cleaner.id, "; ".join(text for _, text in chosen.reasons))
            if visit.cleaner_id is None:
                message = confirmation_message(visit, cleaner)
            else:
                message = substitute_message(visit, cleaner, visit.cleaner_id == customer.regular_cleaner_id,
                                             ctx.familiarity.get((customer.id, cleaner.id), 0))
            return render_template("done.html", visit=visit, customer=customer,
                                   title=f"{cleaner.name} hoitaa käynnin", message=message,
                                   warnings=warnings_for(visit, ctx))
        finally:
            con.close()

    @app.post("/visit/<int:visit_id>/resolve")
    def resolve_visit(visit_id):
        action = request.form.get("action")
        if action not in ("rescheduled", "call_customer"):
            abort(400)
        con = open_db()
        try:
            visit = repo.get_visit(con, visit_id) or abort(404)
            ctx = repo.load_day(con, visit.date)
            if visit not in repo.visits_needing_action(ctx):
                flash("Käynti on jo käsitelty.", "warning")
                return redirect(url_for("index"))
            customer = ctx.customers[visit.customer_id]
            repo.resolve_without_substitute(con, visit, action)
            title = "Käynti siirretään toiseen päivään" if action == "rescheduled" else "Asiakkaalle soitetaan"
            return render_template("done.html", visit=visit, customer=customer, title=title,
                                   message=no_substitute_message(visit), warnings=[])
        finally:
            con.close()

    @app.post("/reset")
    def reset():
        db.init_db(app.config["DB_PATH"])
        flash("Demo palautettiin alkutilaan.", "ok")
        return redirect(url_for("index"))

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
