"""The Forecast page (read-only)."""

from flask import Flask, render_template, request

from budget_planner.web.forecast import (
    DEFAULT_MONTHS,
    forecast_view,
    parse_grouping,
    parse_months,
)
from budget_planner.web.pages import _expenses, _paychecks, _today


def register_report_pages(app: Flask) -> None:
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
