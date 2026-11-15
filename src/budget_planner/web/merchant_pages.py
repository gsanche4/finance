"""The Merchants pages: list, rename in the table, picture dialog, delete (moving expenses)."""

from dataclasses import replace
from uuid import UUID

from flask import Flask, abort, redirect, render_template, request, url_for

from budget_planner.storage.merchant_csv import delete_merchant, update_merchant
from budget_planner.storage.merchant_link import delete_merchant_moving_expenses
from budget_planner.web.icons import delete_icon, save_icon
from budget_planner.web.merchants import (
    check_merchant_name,
    merchant_rows,
    move_targets,
)
from budget_planner.web.messages import add_message
from budget_planner.web.pages import (
    _config,
    _expenses,
    _guarded,
    _merchants,
    _read_upload,
    _write_merchants,
)


TEXT = {"Content-Type": "text/plain; charset=utf-8"}


def _find_merchant(merchant_id: UUID):
    for merchant in _merchants():
        if merchant.id == merchant_id:
            return merchant
    abort(404)


def register_merchant_pages(app: Flask) -> None:
    @app.route("/merchants")
    def merchants():
        rows = merchant_rows(_merchants(), _expenses())
        return render_template("merchants.html", rows=rows)

    @app.post("/merchants/<uuid:merchant_id>")
    def merchant_rename(merchant_id):
        """Rename from the table: answers with the problem, or nothing when it worked."""
        merchant = _find_merchant(merchant_id)
        name, problem = check_merchant_name(
            request.form.get("value", ""), _merchants(), merchant_id
        )
        if problem:
            return problem, 400, TEXT
        _write_merchants(update_merchant, replace(merchant, name=name))
        add_message(f"Renamed {merchant.name} to {name}.")
        return "", 200, TEXT

    @app.post("/merchants/<uuid:merchant_id>/icon")
    def merchant_icon(merchant_id):
        """The picture dialog: a new picture, or the remove button."""
        merchant = _find_merchant(merchant_id)
        data, kind, problem = _read_upload()
        if problem:
            add_message(f"Picture not changed: {problem}.", error=True)
            return redirect(url_for("merchants"))
        if data is not None:
            icon = save_icon(_config("ICONS_DIR"), data, kind)
        elif request.form.get("remove_icon") and merchant.icon is not None:
            icon = None
        else:
            return redirect(url_for("merchants"))
        _write_merchants(update_merchant, replace(merchant, icon=icon))
        delete_icon(_config("ICONS_DIR"), merchant.icon)
        add_message(f"Picture {'changed' if icon else 'removed'} for {merchant.name}.")
        return redirect(url_for("merchants"))

    @app.route("/merchants/<uuid:merchant_id>/delete", methods=["GET", "POST"])
    def merchant_delete(merchant_id):
        merchant = _find_merchant(merchant_id)
        count = sum(1 for e in _expenses() if e.merchant_id == merchant_id)
        targets = move_targets(_merchants(), merchant_id)

        def page(error="", status=200):
            return render_template(
                "merchant_delete.html", merchant=merchant, count=count,
                targets=targets, error=error,
            ), status

        if request.method == "GET":
            return page()

        if count == 0:
            _write_merchants(delete_merchant, merchant_id)
            delete_icon(_config("ICONS_DIR"), merchant.icon)
            add_message(f"Deleted {merchant.name}.")
            return redirect(url_for("merchants"))

        chosen = next(
            (t for t in targets if str(t.id) == request.form.get("move_to", "")), None
        )
        if chosen is None:
            return page("Choose which merchant to move the expenses to.", 400)
        moved, icon = _guarded(lambda: delete_merchant_moving_expenses(
            _config("CSV_PATH"), _config("MERCHANTS_PATH"), merchant_id, chosen.id
        ))
        delete_icon(_config("ICONS_DIR"), icon)
        add_message(
            f"Deleted {merchant.name}. Moved {moved} expense{'s' if moved != 1 else ''} "
            f"to {chosen.name}."
        )
        return redirect(url_for("merchants"))
