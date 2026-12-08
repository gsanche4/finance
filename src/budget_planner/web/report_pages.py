"""The Forecast page (read-only)."""

from flask import Flask, render_template, request

from budget_planner.web.forecast import (
    DEFAULT_MONTHS,
    chart_years,
    year_flow_chart,
    forecast_view,
    parse_grouping,
    parse_months,
)
from datetime import date

from dateutil.relativedelta import relativedelta

from budget_planner.domain.date_range import DateRange
from budget_planner.web.pages import _expenses, _income_through, _paychecks, _today


def register_report_pages(app: Flask) -> None:
    @app.route("/forecast")
    def forecast():
        by = parse_grouping(request.args.get("by", ""))
        months_text = request.args.get("months", "")
        months, problem = parse_months(months_text)
        # One month past the range, so the last pay window has its next check to end on.
        through = DateRange.months_from(_today(), months).end + relativedelta(months=1)
        view = forecast_view(_expenses(), _income_through(through), _today(), by, months)
        today = _today()
        years = chart_years(_paychecks(), today)
        year = request.args.get("year", type=int)
        if year not in years:
            year = today.year
        chart = year_flow_chart(_expenses(), _income_through(date(year + 1, 1, 1)), today, year)
        status = 400 if problem else 200
        return render_template(
            "forecast.html", view=view, problem=problem, chart=chart, years=years, year=year,
            months_text=months_text if problem else str(months),
        ), status
