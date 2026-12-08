from dataclasses import replace
from datetime import date
from uuid import UUID

from flask import (
    Flask,
    abort,
    current_app,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)

from budget_planner.domain.card import Card, card_label
from budget_planner.domain.confirmation import (
    confirm_paid,
    first_unconfirmed,
    last_confirmed,
    start_tracking,
    unconfirm_last,
)
from budget_planner.domain.expense import Expense
from budget_planner.domain.paycheck import Paycheck
from budget_planner.domain.payment_frequency import PaymentFrequency
from budget_planner.storage.card_csv import load_cards
from budget_planner.storage.expense_csv import (
    add_expense,
    delete_expense,
    load_expenses,
    save_expenses,
    update_expense,
)
from budget_planner.domain.merchant import Merchant
from budget_planner.storage.merchant_csv import update_merchant
from budget_planner.storage.merchant_csv import load_merchants
from budget_planner.storage.merchant_link import (
    load_with_merchants,
    link_merchants,
)
from budget_planner.storage.paycheck_csv import load_paychecks
from budget_planner.storage.job_csv import load_jobs
from dateutil.relativedelta import relativedelta
from budget_planner.domain.projection import expected_checks, with_expected_paychecks
from budget_planner.storage.shift_csv import load_shifts
from budget_planner.web.dashboard import dashboard_view
from budget_planner.web.expenses import (
    GROUPINGS,
    BULK_LABELS,
    blank_form_values,
    bulk_change,
    check_form,
    edit_cell,
    cycle_end,
    expense_row,
    expenses_view,
    form_values_for,
    keep_hidden_fields,
)
from budget_planner.web.formatting import titled
from budget_planner.web.icons import (
    MAX_ICON_BYTES,
    check_upload,
    is_icon_name,
)
from budget_planner.web.messages import add_message
from budget_planner.web.security import safe_next


class DataError(Exception):
    """A data file could not be read or written."""


def _config(name: str):
    return current_app.config[name]


def _today():
    return _config("TODAY")()


def _guarded(action):
    try:
        return action()
    except (OSError, ValueError) as error:
        raise DataError(str(error)) from error


def _read(loader, path_name: str):
    return _guarded(lambda: loader(_config(path_name)))


def _expenses() -> list[Expense]:
    """The expenses, each showing its merchant's current name and icon."""
    return _guarded(
        lambda: load_with_merchants(_config("CSV_PATH"), _config("MERCHANTS_PATH"))
    )


def _merchants() -> list[Merchant]:
    return _read(load_merchants, "MERCHANTS_PATH")


def _merchant_names() -> list[str]:
    return sorted((m.name for m in _merchants()), key=str.casefold)


def _cards() -> list[Card]:
    return _read(load_cards, "CARDS_PATH")


def _paychecks() -> list[Paycheck]:
    return _read(load_paychecks, "PAYCHECKS_PATH")


def _jobs():
    return _read(load_jobs, "JOBS_PATH")


def _shifts():
    return _read(load_shifts, "SHIFTS_PATH")


def _income_through(through: date) -> list[Paycheck]:
    """Entered paychecks plus the ones your jobs' shifts say to expect, up to `through`."""
    return with_expected_paychecks(_jobs(), _shifts(), _paychecks(), _today(), through)


def _cycle_paychecks() -> list[Paycheck]:
    """The paychecks (entered or expected) that decide where the current pay cycle ends."""
    return _income_through(_today() + relativedelta(months=2))


def _expected_checks(through: date):
    return expected_checks(_jobs(), _shifts(), _paychecks(), _today(), through)


def _category_names() -> list[str]:
    """Every category, for the forms' suggestions (including ones with no expense yet)."""
    from budget_planner.domain.category import category_counts
    from budget_planner.storage.category_csv import load_categories
    return [
        row.name for row in category_counts(
            _expenses(), _read(load_categories, "CATEGORIES_PATH")
        )
    ]


def _write(action, *args) -> None:
    """Save expenses, then give each a merchant (a new name gets one)."""
    def run():
        action(_config("CSV_PATH"), *args)
        link_merchants(_config("CSV_PATH"), _config("MERCHANTS_PATH"))
    _guarded(run)


def _write_to(path_name: str, action, *args) -> None:
    """Change one of the other data files (cards, paychecks)."""
    _guarded(lambda: action(_config(path_name), *args))


def _write_merchants(action, *args) -> None:
    """Change merchants (expenses read them from merchants.csv each time)."""
    _guarded(lambda: action(_config("MERCHANTS_PATH"), *args))


def _find(expenses: list[Expense], expense_id: UUID) -> Expense:
    for expense in expenses:
        if expense.id == expense_id:
            return expense
    abort(404)


def _go_back(fallback: str):
    return redirect(safe_next(request.form.get("next", ""), url_for(fallback)))


def _read_upload():
    """The picture sent with a form: (data, kind, problem); all None if none was sent."""
    file = request.files.get("icon_file")
    if file is None or not file.filename:
        return None, None, None
    data = file.read(MAX_ICON_BYTES + 1)
    kind, problem = check_upload(data)
    return data, kind, problem


def _describe(expense: Expense) -> str:
    return expense.merchant + (f" ({expense.description})" if expense.description else "")


def register_pages(app: Flask) -> None:
    from budget_planner.web.merchant_pages import register_merchant_pages
    register_merchant_pages(app)
    from budget_planner.web.card_pages import register_card_pages
    from budget_planner.web.income_pages import register_income_pages
    register_card_pages(app)
    register_income_pages(app)
    from budget_planner.web.job_pages import register_job_pages
    register_job_pages(app)
    from budget_planner.web.schedule_pages import register_schedule_pages
    register_schedule_pages(app)
    from budget_planner.web.report_pages import register_report_pages
    register_report_pages(app)
    from budget_planner.web.category_pages import register_category_pages
    register_category_pages(app)

    @app.errorhandler(DataError)
    def data_error(error):
        return render_template(
            "error.html", title="Could Not Load Your Data", message=str(error)
        ), 500

    @app.route("/")
    def dashboard():
        paychecks = _income_through(_today() + relativedelta(months=2))
        view = dashboard_view(_expenses(), paychecks, _today())
        return render_template("dashboard.html", view=view)

    # ---- the expenses list -------------------------------------------------

    @app.route("/expenses")
    def expenses():
        grouping = request.args.get("group", "none")
        if grouping not in GROUPINGS:
            grouping = "none"
        view = expenses_view(
            _expenses(), _cards(), _today(), grouping,
            only_untracked=request.args.get("filter") == "untracked",
            inactive=request.args.get("inactive") == "1",
            sort=request.args.get("sort", ""),
            direction=request.args.get("dir", "asc"),
            paychecks=_cycle_paychecks(),
        )
        cards = _cards()
        return render_template(
            "expenses.html", view=view,
            card_options=_card_options(cards),
            frequency_options=[(f.value, f.value.title()) for f in PaymentFrequency],
            categories=_category_names(),
            merchant_names=_merchant_names(),
        )

    @app.get("/icons/<name>")
    def icon_file(name):
        if not is_icon_name(name):
            abort(404)
        return send_from_directory(_config("ICONS_DIR"), name, max_age=3600)

    # ---- adding, editing, deleting -------------------------------------------

    def _form_page(expense: Expense | None, values, errors, status=200):
        values = {**values, "category": titled(values.get("category", ""))}   # as the tables show it
        cards = _cards()
        categories = _category_names()
        card_options = [("", "(no card)")] + [
            (str(card.id), titled(card.nickname))
            for card in sorted(cards, key=lambda c: c.nickname.casefold())
        ]
        frequency_options = [(f.value, f.value.title()) for f in PaymentFrequency]
        return render_template(
            "expense_form.html",
            expense=expense, values=values, errors=errors,
            categories=categories, merchant_names=_merchant_names(),
            card_options=card_options, frequency_options=frequency_options,
        ), status

    @app.route("/expenses/new", methods=["GET", "POST"])
    def expense_new():
        if request.method == "GET":
            return _form_page(None, blank_form_values(), {})

        expense, errors, values = check_form(request.form, _cards(), categories=_category_names())
        if expense is None or errors:
            return _form_page(None, values, errors, status=400)
        # A new bill is watched from today: it is not flagged for the past.
        expense = start_tracking(expense, _today())
        _write(add_expense, expense)
        add_message(f"Added {_describe(expense)}.")
        return redirect(url_for("expenses"))

    @app.route("/expenses/<uuid:expense_id>", methods=["GET", "POST"])
    def expense_edit(expense_id):
        expense = _find(_expenses(), expense_id)
        if request.method == "GET":
            return _form_page(expense, form_values_for(expense), {})

        updated, errors, values = check_form(request.form, _cards(), expense_id, _category_names())
        if updated is None or errors:
            return _form_page(expense, values, errors, status=400)
        updated = keep_hidden_fields(updated, expense)
        _write(update_expense, updated)
        add_message(f"Saved {_describe(updated)}.")
        return redirect(url_for("expenses"))

    @app.route("/expenses/<uuid:expense_id>/delete", methods=["GET", "POST"])
    def expense_delete(expense_id):
        expense = _find(_expenses(), expense_id)
        if request.method == "GET":
            return render_template("expense_delete.html", expense=expense)
        _write(delete_expense, expense_id)
        add_message(f"Deleted {_describe(expense)}.")
        return redirect(url_for("expenses"))

    # ---- click-to-edit cells and mass changes ----------------------------------

    def _card_options(cards):
        return [("", "(no card)")] + [
            (str(card.id), titled(card.nickname))
            for card in sorted(cards, key=lambda c: c.nickname.casefold())
        ]

    @app.post("/expenses/<uuid:expense_id>/cell")
    def expense_cell(expense_id):
        """Change one field from the table; answers with the row to show."""
        expense = _find(_expenses(), expense_id)
        cards = _cards()
        updated, problem = edit_cell(
            expense, request.form.get("field", ""), request.form.get("value", ""), cards,
            _category_names(),
        )
        if updated is None:
            return problem, 400, {"Content-Type": "text/plain; charset=utf-8"}
        _write(update_expense, updated)
        row = expense_row(
            _find(_expenses(), expense_id), cards, _today(),
            cycle_end(_cycle_paychecks(), _today()),
        )
        page = safe_next(request.form.get("next", ""), url_for("expenses"))
        return render_template(
            "expense_row.html", row=row, page_url=page,
            grouping=request.form.get("group", "none"),
            section=request.form.get("section", ""),
            card_options=_card_options(cards),
        )

    def _chosen(source) -> list[Expense]:
        ids = set()
        for text in source.getlist("ids"):
            try:
                ids.add(UUID(text))
            except ValueError:
                pass
        return [e for e in _expenses() if e.id in ids]

    def _bulk_page(chosen, cards, errors, values, ticked, status=200):
        return render_template(
            "expenses_bulk.html", chosen=chosen, errors=errors, values=values,
            ticked=ticked, labels={e.id: card_label(e.card_id, cards) for e in chosen},
            card_options=_card_options(cards),
            frequency_options=[(f.value, f.value.title()) for f in PaymentFrequency],
            categories=_category_names(),
            merchant_names=_merchant_names(),
        ), status

    def _nothing_selected():
        add_message("Select at least one expense first.", error=True)
        return redirect(url_for("expenses"))

    @app.route("/expenses/bulk", methods=["GET", "POST"])
    def expenses_bulk():
        source = request.form if request.method == "POST" else request.args
        chosen = _chosen(source)
        if not chosen:
            return _nothing_selected()
        cards = _cards()
        if request.method == "GET":
            return _bulk_page(chosen, cards, {}, {"frequency": "monthly"}, set())

        ticked = {f for f in BULK_LABELS if request.form.get(f"change_{f}")}
        values = {f: request.form.get(f, "").strip() for f in BULK_LABELS}
        everything, errors = bulk_change(
            _expenses(), {e.id for e in chosen}, {f: values[f] for f in ticked}, cards,
            _category_names(),
        )
        if everything is None:
            return _bulk_page(chosen, cards, errors, values, ticked, status=400)
        _write(save_expenses, everything)
        count = len(chosen)
        names = ", ".join(BULK_LABELS[f] for f in BULK_LABELS if f in ticked)
        add_message(f"Changed {count} expense{'s' if count != 1 else ''}: {names}.")
        return redirect(url_for("expenses"))

    @app.route("/expenses/delete", methods=["GET", "POST"])
    def expenses_delete():
        source = request.form if request.method == "POST" else request.args
        chosen = _chosen(source)
        if not chosen:
            return _nothing_selected()
        if request.method == "GET":
            return render_template("expenses_delete.html", chosen=chosen)
        everything = [e for e in _expenses() if e not in chosen]
        _write(save_expenses, everything)
        count = len(chosen)
        add_message(f"Deleted {count} expense{'s' if count != 1 else ''}.")
        return redirect(url_for("expenses"))

    # ---- paid, undo, tracking (buttons) ----------------------------------------

    @app.post("/expenses/<uuid:expense_id>/paid")
    def expense_paid(expense_id):
        expense = _find(_expenses(), expense_id)
        today = _today()
        try:
            paid = confirm_paid(expense, today)
        except ValueError as error:
            add_message(f"{_describe(expense)}: {error}.", error=True)
            return _go_back("dashboard")

        confirmed = first_unconfirmed(expense, today).due_date
        following = first_unconfirmed(paid, today)
        after = (
            f" Next due {following.due_date:%m/%d/%y}."
            if following else " No more due dates."
        )
        _write(update_expense, paid)
        add_message(
            f"Confirmed {_describe(expense)} paid for {confirmed:%m/%d/%y}.{after}",
            undo_expense_id=expense.id,
        )
        return _go_back("dashboard")

    @app.post("/expenses/<uuid:expense_id>/undo")
    def expense_undo(expense_id):
        expense = _find(_expenses(), expense_id)
        try:
            reopened = unconfirm_last(expense)
        except ValueError as error:
            add_message(f"{_describe(expense)}: {error}.", error=True)
            return _go_back("dashboard")

        undone = last_confirmed(expense).due_date
        following = first_unconfirmed(reopened, _today())
        after = f" Next due {following.due_date:%m/%d/%y}." if following else ""
        _write(update_expense, reopened)
        add_message(f"Undid {undone:%m/%d/%y} for {_describe(expense)}: it is unpaid again.{after}")
        return _go_back("dashboard")

    @app.post("/expenses/<uuid:expense_id>/track")
    def expense_track(expense_id):
        expense = _find(_expenses(), expense_id)
        tracked = start_tracking(expense, _today())
        _write(update_expense, tracked)
        add_message(f"Now tracking {_describe(expense)}.")
        return _go_back("expenses")

    @app.post("/expenses/start-tracking")
    def start_tracking_all():
        today = _today()
        expenses = _expenses()
        untracked = [
            e for e in expenses
            if e.paid_through is None and first_unconfirmed(e, today) is not None
        ]
        updated = [start_tracking(e, today) for e in expenses]
        _write(save_expenses, updated)
        add_message(
            f"Now tracking {len(untracked)} bill(s). A bill you have not confirmed "
            "by its due date will show as overdue."
        )
        return _go_back("dashboard")
