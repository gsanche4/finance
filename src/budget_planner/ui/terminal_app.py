import sys
from dataclasses import dataclass, replace
from datetime import date
from InquirerPy import inquirer
from budget_planner.domain.card import Card, card_label
from budget_planner.domain.confirmation import (
    confirm_all_overdue,
    confirm_paid,
    first_unconfirmed,
    is_overdue,
    last_confirmed,
    overdue_occurrences,
    start_tracking,
    unconfirm_last,
)
from budget_planner.domain.date_range import DateRange
from budget_planner.domain.expense import Expense
from budget_planner.domain.expense_occurrence import ExpenseOccurrence
from budget_planner.domain.forecast import forecast_by_check, forecast_by_month
from budget_planner.domain.money import Money
from budget_planner.domain.next_occurrences import next_occurrences
from budget_planner.domain.occurrences_in import occurrences_in
from budget_planner.domain.pay_window import (
    check_dates,
    current_pay_window,
    pay_window,
)
from budget_planner.domain.paycheck import Paycheck
from budget_planner.domain.summary import summarize_by_category
from budget_planner.storage.card_csv import (
    add_card,
    delete_card,
    load_cards,
    update_card,
)
from budget_planner.storage.expense_csv import (
    add_expense,
    delete_expense,
    load_expenses,
    save_expenses,
    unassign_card,
    update_expense,
)
from budget_planner.storage.paycheck_csv import (
    add_paycheck,
    delete_paycheck,
    load_paychecks,
    update_paycheck,
)
from budget_planner.ui.category_summary import category_summary_table
from budget_planner.ui.dashboard import dashboard
from budget_planner.ui.expense_detail import expense_detail
from budget_planner.ui.expense_form import prompt_for_expense
from budget_planner.ui.money_text import dollars
from budget_planner.ui.forecast_table import forecast_table
from budget_planner.ui.month_input import parse_month, parse_months_ahead
from budget_planner.ui.pay_window import pay_window_detail
from budget_planner.ui.paycheck_form import prompt_for_paycheck
from budget_planner.ui.prompts import choose_one
from budget_planner.ui.validators import card_nickname_check, validator
from budget_planner.ui.view_expenses import Grouping, view_expenses

GROUPING_CHOICES = {
    "No grouping (soonest due first)": Grouping.NONE,
    "By category": Grouping.CATEGORY,
    "By card": Grouping.CARD,
}


FORECAST_CHOICES = {"By month": False, "By check": True}


def _describe(expense: Expense) -> str:
    detail = expense.description or expense.category
    return f"{expense.merchant} - {detail} (${expense.amount:,.2f})"


@dataclass(frozen=True)
class _ConfirmEntry:
    """One line of the Confirm Paid list.

    `kind` is "track" (start tracking untracked bills), "all_overdue", or
    "one" (a single bill, held in `occurrence`).
    """

    kind: str
    occurrence: ExpenseOccurrence | None = None


def _describe_paycheck(paycheck: Paycheck) -> str:
    return (
        f"{paycheck.check_date:%m/%d/%y} - {paycheck.source} "
        f"({dollars(paycheck.amount)})"
    )


class TerminalApp:
    def __init__(self, csv_path, cards_path, paychecks_path):
        self.csv_path = csv_path
        self.cards_path = cards_path
        self.paychecks_path = paychecks_path
        self.running = True

    def run(self):
        try:
            while self.running:
                self.show_dashboard()
                self.show_main_menu()
        except KeyboardInterrupt:
            print("\nGoodbye!")

    def show_dashboard(self):
        """The home screen, shown on startup and again after every action."""
        expenses = self._load_expenses()
        if expenses is None:
            return
        paychecks = self._load_paychecks() or []
        print()
        print(dashboard(
            expenses, date.today(), paychecks, color=sys.stdout.isatty()
        ))
        print()

    def show_main_menu(self):
        menu_actions = {
            "View Upcoming Expenses": self.show_upcoming_expenses,
            "Confirm Paid": self.show_confirm_paid,
            "Undo Paid": self.show_undo_paid,
            "View an Expense": self.show_expense_details,
            "Category Summary": self.show_category_summary,
            "View Pay Window": self.show_pay_window,
            "Forecast": self.show_forecast,
            "Manage Expenses": self.show_manage_expenses_menu,
            "Manage Cards": self.show_manage_cards_menu,
            "Manage Income": self.show_manage_income_menu,
            "Exit": self.quit,
        }
        choice = inquirer.select(
            message="What action would you like to perform?",
            choices=list(menu_actions),
        ).execute()
        menu_actions[choice]()

    # --- viewing -----------------------------------------------------

    def show_upcoming_expenses(self):
        expenses = self._load_expenses()
        cards = self._load_cards()
        if expenses is None or cards is None:
            return
        choice = inquirer.select(
            message="Group by:", choices=list(GROUPING_CHOICES)
        ).execute()
        view_expenses(
            expenses=expenses,
            today=date.today(),
            cards=cards,
            grouping=GROUPING_CHOICES[choice],
        )

    def show_expense_details(self):
        expenses = self._load_expenses()
        cards = self._load_cards()
        if expenses is None or cards is None:
            return
        expense = self._choose_expense(expenses, "Which expense?")
        if expense is None:
            return
        today = date.today()
        occurrence = first_unconfirmed(expense, today)
        next_due = occurrence.due_date if occurrence else None
        print()
        print(expense_detail(
            expense, next_due, card_label(expense.card_id, cards), today
        ))
        print()

    def show_category_summary(self):
        expenses = self._load_expenses()
        if expenses is None:
            return
        today = date.today()
        text = inquirer.text(
            message="Which month? (YYYY-MM, blank for this month)",
            validate=validator(lambda text: parse_month(text, today)),
        ).execute()
        month = parse_month(text, today)
        summary = summarize_by_category(occurrences_in(expenses, month))
        print()
        print(category_summary_table(summary, month))
        print()

    def show_pay_window(self):
        expenses = self._load_expenses()
        paychecks = self._load_paychecks()
        if expenses is None or paychecks is None:
            return
        dates = check_dates(paychecks)
        if not dates:
            print("There are no paychecks yet. Add one under Manage Income.")
            return

        def describe(check_date: date) -> str:
            income = sum(
                (p.amount for p in paychecks if p.check_date == check_date),
                Money.zero(),
            )
            return f"{check_date:%m/%d/%y} - income {dollars(income)}"

        chosen = choose_one(
            "Which paycheck starts the window?",
            sorted(dates, reverse=True), describe,
        )
        if chosen is None:
            return
        today = date.today()
        current = current_pay_window(paychecks, expenses, today)
        if current is not None and current.date_range.start == chosen:
            window = current
        else:
            window = pay_window(chosen, paychecks, expenses)
        print()
        print(pay_window_detail(window, color=sys.stdout.isatty(), today=today))
        print()

    def show_forecast(self):
        expenses = self._load_expenses()
        paychecks = self._load_paychecks()
        if expenses is None or paychecks is None:
            return
        text = inquirer.text(
            message="How many months ahead? (1-60, blank for 3)",
            validate=validator(parse_months_ahead),
        ).execute()
        choice = inquirer.select(
            message="Show it by:", choices=list(FORECAST_CHOICES)
        ).execute()
        by_check = FORECAST_CHOICES[choice]

        today = date.today()
        date_range = DateRange.months_from(today, parse_months_ahead(text))
        build = forecast_by_check if by_check else forecast_by_month
        forecast = build(expenses, paychecks, date_range, today)
        print()
        print(forecast_table(
            forecast, date_range, by_check, color=sys.stdout.isatty()
        ))
        print()

    def show_confirm_paid(self):
        """Confirm bills as paid, one after another, until you cancel."""
        while True:
            expenses = self._load_expenses()
            if expenses is None:
                return
            today = date.today()
            due = next_occurrences(expenses, today)
            if not due:
                print("There is nothing to confirm.")
                return
            overdue_count = sum(
                len(overdue_occurrences(e, today)) for e in expenses
            )
            untracked = [
                e for e in expenses
                if e.paid_through is None
                and first_unconfirmed(e, today) is not None
            ]
            entries = []
            if untracked:
                entries.append(_ConfirmEntry("track"))
            if overdue_count:
                entries.append(_ConfirmEntry("all_overdue"))
            entries += [_ConfirmEntry("one", occurrence) for occurrence in due]

            def describe(entry: _ConfirmEntry) -> str:
                if entry.kind == "track":
                    return (
                        f"Start tracking {len(untracked)} bill(s): count "
                        "everything before today as paid"
                    )
                if entry.kind == "all_overdue":
                    return f"Mark all {overdue_count} overdue bill(s) as paid"
                occurrence = entry.occurrence
                late = "  OVERDUE" if is_overdue(occurrence, today) else ""
                return (
                    f"{occurrence.due_date:%m/%d/%y}  "
                    f"{_describe(occurrence.expense)}{late}"
                )

            chosen = choose_one("Which bill is paid?", entries, describe)
            if chosen is None:
                return

            if chosen.kind == "track":
                updated = [start_tracking(e, today) for e in expenses]
                self._save(
                    lambda: save_expenses(self.csv_path, updated),
                    f"Now tracking {len(untracked)} bill(s). One you have not "
                    "confirmed by its due date will show as overdue. To mark "
                    "an earlier bill unpaid, use Undo Paid.",
                )
                continue

            if chosen.kind == "all_overdue":
                updated = [confirm_all_overdue(e, today) for e in expenses]
                self._save(
                    lambda: save_expenses(self.csv_path, updated),
                    f"Marked {overdue_count} overdue bill(s) as paid.",
                )
                continue

            expense = chosen.occurrence.expense
            paid = confirm_paid(expense, today)
            following = first_unconfirmed(paid, today)
            after = (
                f" Next due {following.due_date:%m/%d/%y}."
                if following else " No more due dates."
            )
            self._save(
                lambda: update_expense(self.csv_path, paid),
                f"Confirmed {_describe(expense)} paid for "
                f"{chosen.occurrence.due_date:%m/%d/%y}.{after} "
                "Wrong one? Use Undo Paid.",
            )

    def show_undo_paid(self):
        """Take back the most recent confirmed payment of one expense.

        One step at a time (then back to the dashboard), so an extra click
        cannot quietly undo a second payment. Run it again to go back further.
        """
        expenses = self._load_expenses()
        if expenses is None:
            return
        paid = [e for e in expenses if last_confirmed(e) is not None]
        if not paid:
            print("There is nothing to undo.")
            return
        ordered = sorted(
            paid, key=lambda e: (e.category, e.merchant, e.description or "")
        )

        def describe(expense: Expense) -> str:
            last_paid = last_confirmed(expense).due_date
            return f"{_describe(expense)} - last paid {last_paid:%m/%d/%y}"

        chosen = choose_one(
            "Whose last confirmed payment do you want to undo?",
            ordered, describe,
        )
        if chosen is None:
            return

        undone = last_confirmed(chosen).due_date
        reopened = unconfirm_last(chosen)
        following = first_unconfirmed(reopened, date.today())
        after = f" Next due {following.due_date:%m/%d/%y}." if following else ""
        self._save(
            lambda: update_expense(self.csv_path, reopened),
            f"Undid {undone:%m/%d/%y} for {_describe(chosen)}: "
            f"it is unpaid again.{after}",
        )

    # --- managing expenses -------------------------------------------

    def show_manage_expenses_menu(self):
        menu_actions = {
            "Add an expense": self.add_expense,
            "Edit an expense": self.edit_expense,
            "Delete an expense": self.delete_expense,
            "Back": None,
        }
        self._run_submenu("Manage expenses:", menu_actions)

    def add_expense(self):
        expenses = self._load_expenses()
        cards = self._load_cards()
        if expenses is None or cards is None:
            return
        expense = prompt_for_expense(self._categories(expenses), cards)
        if expense is None:
            print("Cancelled. Nothing was saved.")
            return
        expense = start_tracking(expense, date.today())
        self._save(lambda: add_expense(self.csv_path, expense),
                   f"Added {_describe(expense)}.")

    def edit_expense(self):
        expenses = self._load_expenses()
        cards = self._load_cards()
        if expenses is None or cards is None:
            return
        chosen = self._choose_expense(expenses, "Which expense do you want to edit?")
        if chosen is None:
            return
        updated = prompt_for_expense(
            self._categories(expenses), cards, existing=chosen
        )
        if updated is None:
            print("Cancelled. Nothing was changed.")
            return
        self._save(lambda: update_expense(self.csv_path, updated),
                   f"Updated {_describe(updated)}.")

    def delete_expense(self):
        expenses = self._load_expenses()
        if expenses is None:
            return
        chosen = self._choose_expense(expenses, "Which expense do you want to delete?")
        if chosen is None:
            return
        confirmed = inquirer.confirm(
            message=f"Delete {_describe(chosen)}? This cannot be undone.",
            default=False,
        ).execute()
        if not confirmed:
            print("Nothing was deleted.")
            return
        self._save(lambda: delete_expense(self.csv_path, chosen.id),
                   f"Deleted {_describe(chosen)}.")

    # --- managing cards ----------------------------------------------

    def show_manage_cards_menu(self):
        menu_actions = {
            "Add a card": self.add_card,
            "Rename a card": self.rename_card,
            "Delete a card": self.delete_card,
            "Back": None,
        }
        self._run_submenu("Manage cards:", menu_actions)

    def add_card(self):
        cards = self._load_cards()
        if cards is None:
            return
        nickname = inquirer.text(
            message="Card nickname:",
            validate=validator(card_nickname_check(cards)),
        ).execute()
        card = Card(nickname=nickname)
        self._save(lambda: add_card(self.cards_path, card),
                   f"Added card {card.nickname!r}.")

    def rename_card(self):
        cards = self._load_cards()
        if cards is None:
            return
        chosen = self._choose_card(cards, "Which card do you want to rename?")
        if chosen is None:
            return
        nickname = inquirer.text(
            message="New nickname:",
            default=chosen.nickname,
            validate=validator(card_nickname_check(cards, renaming=chosen)),
        ).execute()
        renamed = replace(chosen, nickname=nickname)
        self._save(lambda: update_card(self.cards_path, renamed),
                   f"Renamed to {renamed.nickname!r}.")

    def delete_card(self):
        cards = self._load_cards()
        expenses = self._load_expenses()
        if cards is None or expenses is None:
            return
        chosen = self._choose_card(cards, "Which card do you want to delete?")
        if chosen is None:
            return
        using = sum(1 for expense in expenses if expense.card_id == chosen.id)
        note = f" {using} expense(s) use it and will be set to no card." if using else ""
        confirmed = inquirer.confirm(
            message=f"Delete card {chosen.nickname!r}?{note}", default=False
        ).execute()
        if not confirmed:
            print("Nothing was deleted.")
            return

        def remove():
            # Clear the card from expenses first. If something fails part way,
            # the worst case is a card nobody uses, never an expense that
            # points at a card that no longer exists.
            unassign_card(self.csv_path, chosen.id)
            delete_card(self.cards_path, chosen.id)

        self._save(remove, f"Deleted card {chosen.nickname!r}.")

    # --- managing income ---------------------------------------------

    def show_manage_income_menu(self):
        menu_actions = {
            "Add a paycheck": self.add_paycheck,
            "Edit a paycheck": self.edit_paycheck,
            "Delete a paycheck": self.delete_paycheck,
            "Back": None,
        }
        self._run_submenu("Manage income:", menu_actions)

    def add_paycheck(self):
        paychecks = self._load_paychecks()
        if paychecks is None:
            return
        paycheck = prompt_for_paycheck(self._sources(paychecks))
        if paycheck is None:
            print("Cancelled. Nothing was saved.")
            return
        self._save(lambda: add_paycheck(self.paychecks_path, paycheck),
                   f"Added {_describe_paycheck(paycheck)}.")

    def edit_paycheck(self):
        paychecks = self._load_paychecks()
        if paychecks is None:
            return
        chosen = self._choose_paycheck(paychecks, "Which paycheck do you want to edit?")
        if chosen is None:
            return
        updated = prompt_for_paycheck(self._sources(paychecks), existing=chosen)
        if updated is None:
            print("Cancelled. Nothing was changed.")
            return
        self._save(lambda: update_paycheck(self.paychecks_path, updated),
                   f"Updated {_describe_paycheck(updated)}.")

    def delete_paycheck(self):
        paychecks = self._load_paychecks()
        if paychecks is None:
            return
        chosen = self._choose_paycheck(paychecks, "Which paycheck do you want to delete?")
        if chosen is None:
            return
        confirmed = inquirer.confirm(
            message=f"Delete {_describe_paycheck(chosen)}? This cannot be undone.",
            default=False,
        ).execute()
        if not confirmed:
            print("Nothing was deleted.")
            return
        self._save(lambda: delete_paycheck(self.paychecks_path, chosen.id),
                   f"Deleted {_describe_paycheck(chosen)}.")

    def quit(self):
        print("Goodbye!")
        self.running = False

    # --- helpers -----------------------------------------------------

    @staticmethod
    def _run_submenu(message: str, menu_actions: dict) -> None:
        while True:
            choice = inquirer.select(
                message=message, choices=list(menu_actions)
            ).execute()
            action = menu_actions[choice]
            if action is None:
                return
            action()

    def _load_expenses(self) -> list[Expense] | None:
        try:
            return load_expenses(self.csv_path)
        except (OSError, ValueError) as error:
            print(f"Could not load expenses: {error}")
            return None

    def _load_cards(self) -> list[Card] | None:
        try:
            return load_cards(self.cards_path)
        except (OSError, ValueError) as error:
            print(f"Could not load cards: {error}")
            return None

    def _load_paychecks(self) -> list[Paycheck] | None:
        try:
            return load_paychecks(self.paychecks_path)
        except (OSError, ValueError) as error:
            print(f"Could not load paychecks: {error}")
            return None

    def _save(self, action, success_message: str) -> None:
        try:
            action()
        except (OSError, ValueError) as error:
            print(f"Could not save: {error}")
            return
        print(success_message)

    @staticmethod
    def _categories(expenses: list[Expense]) -> list[str]:
        return sorted({expense.category for expense in expenses})

    @staticmethod
    def _sources(paychecks: list[Paycheck]) -> list[str]:
        return sorted({paycheck.source for paycheck in paychecks})

    @staticmethod
    def _choose_expense(
        expenses: list[Expense], message: str
    ) -> Expense | None:
        if not expenses:
            print("There are no expenses yet.")
            return None
        ordered = sorted(
            expenses,
            key=lambda e: (e.category, e.merchant, e.description or ""),
        )
        return choose_one(message, ordered, _describe)

    @staticmethod
    def _choose_card(cards: list[Card] | None, message: str) -> Card | None:
        if cards is None:
            return None
        if not cards:
            print("There are no cards yet.")
            return None
        ordered = sorted(cards, key=lambda c: c.nickname.casefold())
        return choose_one(message, ordered, lambda card: card.nickname)

    @staticmethod
    def _choose_paycheck(
        paychecks: list[Paycheck] | None, message: str
    ) -> Paycheck | None:
        if paychecks is None:
            return None
        if not paychecks:
            print("There are no paychecks yet.")
            return None
        ordered = sorted(paychecks, key=lambda p: (p.check_date, p.source), reverse=True)
        return choose_one(message, ordered, _describe_paycheck)
