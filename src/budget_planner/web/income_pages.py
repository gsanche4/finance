"""The Income page: a table edited in place, rows added and deleted from it."""

from uuid import UUID

from flask import Flask, abort, redirect, render_template, request, url_for

from budget_planner.domain.income_summary import (
    known_sources,
    paychecks_in_year,
    summarize_by_source,
    summarize_income,
    years_with_paychecks,
)
from budget_planner.domain.paycheck import Paycheck
from budget_planner.storage.paycheck_csv import (
    add_paycheck,
    save_paychecks,
    update_paycheck,
)
from budget_planner.web.income import (
    FORM_FIELDS,
    check_form,
    describe_errors,
    edit_cell,
    income_trend_chart,
    newest_first,
)
from budget_planner.web.messages import add_message
from budget_planner.web.schedule_pages import schedule_page
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from budget_planner.web.pages import _expected_checks, _jobs, _paychecks, _today, _write_to

TEXT = {"Content-Type": "text/plain; charset=utf-8"}


def _find_paycheck(paycheck_id: UUID) -> Paycheck:
    for paycheck in _paychecks():
        if paycheck.id == paycheck_id:
            return paycheck
    abort(404)


def _describe(paycheck: Paycheck) -> str:
    return f"{paycheck.source} on {paycheck.check_date:%m/%d/%y}"


def _chosen(source) -> list[Paycheck]:
    ids = set()
    for text in source.getlist("ids"):
        try:
            ids.add(UUID(text))
        except ValueError:
            pass
    return [p for p in _paychecks() if p.id in ids]


def register_income_pages(app: Flask) -> None:
    @app.route("/income")
    def income():
        """Paychecks, or the shift calendar. With no `view`, the calendar once a job exists."""
        view = request.args.get("view") or ("schedule" if _jobs() else "paychecks")
        if view == "schedule":
            return schedule_page()
        # Checks from the last two weeks to three months ahead that you have not entered yet.
        today = _today()
        expected = [
            check for check in _expected_checks(today + relativedelta(months=3))
            if check.check_date >= today - timedelta(days=14)
        ]
        # The summary is for one calendar year of entered paychecks (never expected ones).
        entered = _paychecks()
        years = years_with_paychecks(entered, today)
        year = request.args.get("year", type=int)
        if year not in years:
            year = today.year
        in_year = paychecks_in_year(entered, year)
        return render_template(
            "income.html", paychecks=newest_first(entered),
            expected=expected, has_jobs=bool(_jobs()),
            years=years, year=year,
            summary=summarize_income(in_year),
            by_source=summarize_by_source(in_year),
            trend=income_trend_chart(in_year, year),
            sources=known_sources(entered),
        )

    @app.post("/income/add")
    def paycheck_add():
        """Save a row typed into the table; answers with the new row's id or the problem."""
        paycheck, errors, _ = check_form({name: request.form.get(name, "") for name in FORM_FIELDS})
        if paycheck is None:
            return describe_errors(errors), 400, TEXT
        _write_to("PAYCHECKS_PATH", add_paycheck, paycheck)
        add_message(f"Added paycheck: {_describe(paycheck)}.")
        return str(paycheck.id), 200, TEXT

    @app.post("/income/<uuid:paycheck_id>/cell")
    def paycheck_cell(paycheck_id):
        """Change one field from the table; answers with the row to show."""
        paycheck = _find_paycheck(paycheck_id)
        updated, problem = edit_cell(
            paycheck, request.form.get("field", ""), request.form.get("value", "")
        )
        if updated is None:
            return problem, 400, TEXT
        _write_to("PAYCHECKS_PATH", update_paycheck, updated)
        return render_template("income_row.html", paycheck=_find_paycheck(paycheck_id))

    @app.route("/income/delete", methods=["GET", "POST"])
    def paychecks_delete():
        source = request.form if request.method == "POST" else request.args
        chosen = _chosen(source)
        if not chosen:
            add_message("Select at least one paycheck first.", error=True)
            return redirect(url_for("income"))
        if request.method == "GET":
            return render_template("paychecks_delete.html", chosen=newest_first(chosen))
        gone = {p.id for p in chosen}
        _write_to(
            "PAYCHECKS_PATH", save_paychecks,
            [p for p in _paychecks() if p.id not in gone],
        )
        count = len(chosen)
        add_message(f"Deleted {count} paycheck{'s' if count != 1 else ''}.")
        return redirect(url_for("income"))
