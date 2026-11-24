"""The Income schedule: a month calendar; click a day to add, change or remove its shifts."""

from uuid import UUID

from flask import Flask, abort, redirect, render_template, request, url_for

from budget_planner.domain.shift import Shift
from budget_planner.storage.shift_csv import add_shift, delete_shift, update_shift
from budget_planner.web.formatting import clock
from budget_planner.web.messages import add_message
from budget_planner.web.pages import _jobs, _shifts, _today, _write_to
from budget_planner.web.schedule import schedule_view
from budget_planner.web.shifts import check_form

NEW = "new"       # the form target for the Add shift form (an edit uses the shift's id)


def schedule_page(day_text="", target="", errors=None, values=None, status=200):
    """The calendar. After a refused form it comes back with the problem beside the field."""
    view = schedule_view(
        _jobs(), _shifts(), _today(),
        request.args.get("month", ""), day_text or request.args.get("day", ""),
    )
    return render_template(
        "schedule.html", view=view, target=target, errors=errors or {}, values=values or {},
    ), status


def _find_shift(shift_id: UUID) -> Shift:
    for shift in _shifts():
        if shift.id == shift_id:
            return shift
    abort(404)


def _describe(shift: Shift) -> str:
    return f"{shift.day:%m/%d/%y} {clock(shift.start)} to {clock(shift.end)}"


def _back_to(shift: Shift):
    return redirect(url_for("income", view="schedule", day=shift.day.isoformat()))


def register_schedule_pages(app: Flask) -> None:
    @app.post("/income/shifts/add")
    def shift_add():
        shift, errors, values = check_form(request.form, _jobs())
        if shift is None:
            return schedule_page(values.get("day", ""), NEW, errors, values, 400)
        _write_to("SHIFTS_PATH", add_shift, shift)
        add_message(f"Added shift {_describe(shift)}.")
        return _back_to(shift)

    @app.post("/income/shifts/<uuid:shift_id>/edit")
    def shift_edit(shift_id):
        shift = _find_shift(shift_id)
        form = {
            "job_id": str(shift.job_id), "day": shift.day.isoformat(),
            "start": request.form.get("start", ""), "end": request.form.get("end", ""),
            **{name: request.form.get(name, "") for name in ("meal_minutes", "actual_start", "actual_end", "actual_meal_minutes")},
        }
        updated, errors, values = check_form(form, _jobs(), existing=shift)
        if updated is None:
            return schedule_page(shift.day.isoformat(), str(shift_id), errors, values, 400)
        _write_to("SHIFTS_PATH", update_shift, updated)
        add_message(f"Saved shift {_describe(updated)}.")
        return _back_to(updated)

    @app.post("/income/shifts/<uuid:shift_id>/delete")
    def shift_delete(shift_id):
        shift = _find_shift(shift_id)
        _write_to("SHIFTS_PATH", delete_shift, shift_id)
        add_message(f"Deleted shift {_describe(shift)}.")
        return _back_to(shift)
