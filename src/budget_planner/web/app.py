from datetime import date
import secrets
from pathlib import Path

from flask import Flask, render_template, request

from budget_planner.web.formatting import FILTERS
from budget_planner.web.icons import MAX_ICON_BYTES
from budget_planner.web.messages import pop_messages
from budget_planner.web.pages import register_pages
from budget_planner.web.security import (
    add_security_headers,
    check_request,
    csrf_token,
)


def create_app(
    csv_path, cards_path, paychecks_path, today=date.today, secret_key=None,
    icons_dir=None, merchants_path=None, categories_path=None,
    jobs_path=None, shifts_path=None,
) -> Flask:
    """The web app, reading the three data files.

    `today` is a function so tests can fix the date. `secret_key` signs the
    session cookie (the CSRF token and notices live there); it is random per
    run unless given, which is fine for an app on your own computer.
    """
    app = Flask(__name__)
    app.jinja_env.filters.update(FILTERS)
    app.jinja_env.globals["csrf_token"] = csrf_token
    # The page being shown, so a button can send you back to it afterwards.
    app.jinja_env.globals["here"] = lambda: request.full_path.rstrip("?")
    app.config.update(
        CSV_PATH=csv_path,
        CARDS_PATH=cards_path,
        PAYCHECKS_PATH=paychecks_path,
        TODAY=today,
        SECRET_KEY=secret_key or secrets.token_hex(32),
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True,
        ICONS_DIR=icons_dir or Path(csv_path).parent / "icons",
        MERCHANTS_PATH=merchants_path or Path(csv_path).parent / "merchants.csv",
        CATEGORIES_PATH=categories_path or Path(csv_path).parent / "categories.csv",
        JOBS_PATH=jobs_path or Path(csv_path).parent / "jobs.csv",
        SHIFTS_PATH=shifts_path or Path(csv_path).parent / "shifts.csv",
        # Room for one icon plus the form; bigger requests are refused early.
        MAX_CONTENT_LENGTH=MAX_ICON_BYTES + 64 * 1024,
    )

    app.before_request(check_request)
    app.after_request(add_security_headers)

    @app.context_processor
    def inject_messages():
        return {"messages": pop_messages()}

    @app.errorhandler(404)
    def not_found(error):
        return render_template(
            "error.html", title="Page Not Found",
            message="There is no page at that address.",
        ), 404

    @app.errorhandler(403)
    def forbidden(error):
        return render_template(
            "error.html", title="That Request Was Refused",
            message="Your session may have expired, or the request did not "
                    "come from this app. Go back to the page, reload it, and "
                    "try again.",
        ), 403

    @app.errorhandler(413)
    def too_large(error):
        return render_template(
            "error.html", title="That Upload Is Too Large",
            message="Icons can be up to 256 KB. Go back and pick a smaller picture.",
        ), 413

    register_pages(app)
    return app
