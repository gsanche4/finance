"""The Categories pages: list and add, rename, delete (moving expenses)."""

from flask import Flask, abort, redirect, render_template, request, url_for

from budget_planner.domain.category import category_counts
from budget_planner.storage.category_csv import (
    add_category,
    delete_category_moving_expenses,
    load_categories,
    rename_category,
)
from budget_planner.web.categories import (
    check_category_name,
    find_category,
    move_targets,
)
from budget_planner.web.messages import add_message
from budget_planner.web.pages import _config, _expenses, _guarded, _read


def category_rows():
    """Every category with its expense count."""
    return category_counts(_expenses(), _read(load_categories, "CATEGORIES_PATH"))


def _plural(count: int) -> str:
    return f"{count} expense{'s' if count != 1 else ''}"


def register_category_pages(app: Flask) -> None:
    def _chosen(rows):
        row = find_category(rows, request.values.get("name", ""))
        if row is None:
            abort(404)
        return row

    @app.route("/categories", methods=["GET", "POST"])
    def categories():
        rows = category_rows()
        if request.method == "GET":
            return render_template("categories.html", rows=rows, values={}, errors={})

        name, problem = check_category_name(
            request.form.get("name", ""), [r.name for r in rows]
        )
        if problem:
            return render_template(
                "categories.html", rows=rows, values={"name": request.form.get("name", "")},
                errors={"name": problem},
            ), 400
        _guarded(lambda: add_category(
            _config("CSV_PATH"), _config("CATEGORIES_PATH"), name
        ))
        add_message(f"Added {name}.")
        return redirect(url_for("categories"))

    @app.route("/categories/rename", methods=["GET", "POST"])
    def category_rename():
        rows = category_rows()
        row = _chosen(rows)
        if request.method == "GET":
            return render_template(
                "category_form.html", category=row, values={"name": row.name}, errors={}
            )
        name, problem = check_category_name(
            request.form.get("new_name", ""),
            [r.name for r in move_targets(rows, row.name)],
        )
        if problem:
            return render_template(
                "category_form.html", category=row,
                values={"name": request.form.get("new_name", "")}, errors={"name": problem},
            ), 400
        _guarded(lambda: rename_category(
            _config("CSV_PATH"), _config("CATEGORIES_PATH"), row.name, name
        ))
        add_message(f"Renamed {row.name} to {name}.")
        return redirect(url_for("categories"))

    @app.route("/categories/delete", methods=["GET", "POST"])
    def category_delete():
        rows = category_rows()
        row = _chosen(rows)
        targets = move_targets(rows, row.name)

        def page(error="", status=200):
            return render_template(
                "category_delete.html", category=row, targets=targets, error=error
            ), status

        if request.method == "GET":
            return page()

        move_to = None
        if row.count:
            chosen = next(
                (t for t in targets if t.name == request.form.get("move_to", "")), None
            )
            if chosen is None:
                return page("Choose which category to move the expenses to.", 400)
            move_to = chosen.name
        moved = _guarded(lambda: delete_category_moving_expenses(
            _config("CSV_PATH"), _config("CATEGORIES_PATH"), row.name, move_to
        ))
        suffix = f" Moved {_plural(moved)} to {move_to}." if moved else ""
        add_message(f"Deleted {row.name}.{suffix}")
        return redirect(url_for("categories"))
