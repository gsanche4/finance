"""The report pages: Pay windows, Forecast and Categories (read-only)."""

from datetime import date

from flask import Flask, render_template, request

from budget_planner.web.categories import categories_view, parse_month
from budget_planner.web.forecast import (
    DEFAULT_MONTHS,
    forecast_view,
    parse_grouping,
    parse_months,
)
from budget_planner.web.pages import _expenses, _paychecks, _today
from budget_planner.web.pay_windows import default_check_date, pay_windows_view


def register_report_pages(app: Flask) -> None:
    @app.route("/pay-windows")
    def pay_windows():
        expenses, paychecks, today = _expenses(), _paychecks(), _today()
        text = request.args.get("check", "").strip()
        problem = ""
        selected = None
        if text:
            try:
                selected = date.fromisoformat(text)
            except ValueError:
                problem = "That is not a date."
        if selected is None:
            selected = default_check_date(paychecks, expenses, today)
        view = pay_windows_view(expenses, paychecks, today, selected)
        if text and not problem and view.window is None:
            problem = "No paycheck has that check date."
            view = pay_windows_view(
                expenses, paychecks, today, default_check_date(paychecks, expenses, today)
            )
        return render_template("pay_windows.html", view=view, problem=problem, today=today)

    @app.route("/forecast")
    def forecast():
        by = parse_grouping(request.args.get("by", ""))
        months_text = request.args.get("months", "")
        months, problem = parse_months(months_text)
        view = forecast_view(_expenses(), _paychecks(), _today(), by, months)
        status = 400 if problem else 200
        return render_template(
            "forecast.html", view=view, problem=problem,
            months_text=months_text if problem else str(months),
        ), status

    @app.route("/categories")
    def categories():
        today = _today()
        month_start = parse_month(request.args.get("month", ""), today)
        problem = ""
        if month_start is None:
            problem = "Enter a month like 2026-11."
            month_start = today.replace(day=1)
        view = categories_view(_expenses(), month_start)
        return render_template("categories.html", view=view, problem=problem), (
            400 if problem else 200
        )
