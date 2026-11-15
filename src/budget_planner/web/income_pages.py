"""The Income pages: list, add, edit, delete paychecks."""

from uuid import UUID

from flask import Flask, abort, redirect, render_template, request, url_for

from budget_planner.domain.paycheck import Paycheck
from budget_planner.storage.paycheck_csv import (
    add_paycheck,
    delete_paycheck,
    update_paycheck,
)
from budget_planner.web.income import (
    blank_form_values,
    check_form,
    form_values_for,
    newest_first,
)
from budget_planner.web.messages import add_message
from budget_planner.web.pages import _paychecks, _write_to


def _find_paycheck(paycheck_id: UUID) -> Paycheck:
    for paycheck in _paychecks():
        if paycheck.id == paycheck_id:
            return paycheck
    abort(404)


def _describe(paycheck: Paycheck) -> str:
    return f"{paycheck.source} on {paycheck.check_date:%m/%d/%y}"


def register_income_pages(app: Flask) -> None:
    def _form_page(paycheck, values, errors, status=200):
        return render_template(
            "paycheck_form.html", paycheck=paycheck, values=values, errors=errors
        ), status

    @app.route("/income")
    def income():
        return render_template("income.html", paychecks=newest_first(_paychecks()))

    @app.route("/income/new", methods=["GET", "POST"])
    def paycheck_new():
        if request.method == "GET":
            return _form_page(None, blank_form_values(), {})
        paycheck, errors, values = check_form(request.form)
        if paycheck is None:
            return _form_page(None, values, errors, 400)
        _write_to("PAYCHECKS_PATH", add_paycheck, paycheck)
        add_message(f"Added paycheck: {_describe(paycheck)}.")
        return redirect(url_for("income"))

    @app.route("/income/<uuid:paycheck_id>", methods=["GET", "POST"])
    def paycheck_edit(paycheck_id):
        paycheck = _find_paycheck(paycheck_id)
        if request.method == "GET":
            return _form_page(paycheck, form_values_for(paycheck), {})
        updated, errors, values = check_form(request.form, paycheck_id)
        if updated is None:
            return _form_page(paycheck, values, errors, 400)
        _write_to("PAYCHECKS_PATH", update_paycheck, updated)
        add_message(f"Saved paycheck: {_describe(updated)}.")
        return redirect(url_for("income"))

    @app.route("/income/<uuid:paycheck_id>/delete", methods=["GET", "POST"])
    def paycheck_delete(paycheck_id):
        paycheck = _find_paycheck(paycheck_id)
        if request.method == "GET":
            return render_template("paycheck_delete.html", paycheck=paycheck)
        _write_to("PAYCHECKS_PATH", delete_paycheck, paycheck_id)
        add_message(f"Deleted paycheck: {_describe(paycheck)}.")
        return redirect(url_for("income"))
