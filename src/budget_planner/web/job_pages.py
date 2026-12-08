"""The Jobs pages (under Manage): a table, a form to add or edit, and a delete that asks first."""

from uuid import UUID

from flask import Flask, abort, redirect, render_template, request, url_for

from budget_planner.domain.job import Job
from budget_planner.storage.job_csv import add_job, delete_job, update_job
from budget_planner.storage.shift_csv import save_shifts
from budget_planner.web.jobs import (
    DAY_CHOICES,
    FREQUENCY_LABELS,
    JobRow,
    blank_form_values,
    check_form,
    describe_errors,
    edit_cell,
    form_values_for,
    job_rows,
)
from budget_planner.web.messages import add_message
from budget_planner.web.pages import _jobs, _shifts, _today, _write_to

TEXT = {"Content-Type": "text/plain; charset=utf-8"}


def _find_job(job_id: UUID) -> Job:
    for job in _jobs():
        if job.id == job_id:
            return job
    abort(404)


def _form_page(job: Job | None, values, errors, status=200):
    return render_template(
        "job_form.html", job=job, values=values, errors=errors,
        frequency_options=[(f.value, label) for f, label in FREQUENCY_LABELS.items()],
        day_options=DAY_CHOICES,
    ), status


def register_job_pages(app: Flask) -> None:
    @app.route("/jobs")
    def jobs():
        return render_template("jobs.html", rows=job_rows(_jobs(), _today()))

    @app.route("/jobs/new", methods=["GET", "POST"])
    def job_new():
        if request.method == "GET":
            return _form_page(None, blank_form_values(), {})
        job, errors, values = check_form(request.form, _jobs())
        if job is None:
            return _form_page(None, values, errors, 400)
        _write_to("JOBS_PATH", add_job, job)
        add_message(f"Added job {job.name}.")
        return redirect(url_for("jobs"))

    @app.route("/jobs/<uuid:job_id>/edit", methods=["GET", "POST"])
    def job_edit(job_id):
        job = _find_job(job_id)
        if request.method == "GET":
            return _form_page(job, form_values_for(job), {})
        updated, errors, values = check_form(request.form, _jobs(), job_id)
        if updated is None:
            return _form_page(job, values, errors, 400)
        _write_to("JOBS_PATH", update_job, updated)
        add_message(f"Saved job {updated.name}.")
        return redirect(url_for("jobs"))

    @app.post("/jobs/<uuid:job_id>/cell")
    def job_cell(job_id):
        """Change one field from the table; answers with the row to show."""
        job = _find_job(job_id)
        updated, problem = edit_cell(
            job, _jobs(), request.form.get("field", ""), request.form.get("value", "")
        )
        if updated is None:
            return problem, 400, TEXT
        _write_to("JOBS_PATH", update_job, updated)
        return render_template("job_row.html", row=JobRow(_find_job(job_id), _today()))

    @app.route("/jobs/<uuid:job_id>/delete", methods=["GET", "POST"])
    def job_delete(job_id):
        job = _find_job(job_id)
        count = sum(1 for shift in _shifts() if shift.job_id == job_id)
        if request.method == "GET":
            return render_template("job_delete.html", job=job, count=count)
        # Shifts first, so a crash in between never leaves shifts for a missing job.
        _write_to(
            "SHIFTS_PATH", save_shifts,
            [shift for shift in _shifts() if shift.job_id != job_id],
        )
        _write_to("JOBS_PATH", delete_job, job_id)
        add_message(
            f"Deleted job {job.name} and its {count} shift{'s' if count != 1 else ''}."
        )
        return redirect(url_for("jobs"))
