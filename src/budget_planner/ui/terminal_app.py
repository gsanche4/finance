from dataclasses import replace
from datetime import date
from InquirerPy import inquirer
from budget_planner.domain.card import Card, card_label
from budget_planner.domain.expense import Expense
from budget_planner.domain.schedule import first_occurrence_on_or_after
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
    unassign_card,
    update_expense,
)
from budget_planner.ui.expense_detail import expense_detail
from budget_planner.ui.expense_form import prompt_for_expense
from budget_planner.ui.prompts import choose_one
from budget_planner.ui.validators import card_nickname_check, validator
from budget_planner.ui.view_expenses import Grouping, view_expenses

GROUPING_CHOICES = {
    "No grouping (soonest due first)": Grouping.NONE,
    "By category": Grouping.CATEGORY,
    "By card": Grouping.CARD,
}


def _describe(expense: Expense) -> str:
    detail = expense.description or expense.category
    return f"{expense.merchant} - {detail} (${expense.amount:,.2f})"


class TerminalApp:
    def __init__(self, csv_path, cards_path):
        self.csv_path = csv_path
        self.cards_path = cards_path
        self.running = True

    def run(self):
        try:
            while self.running:
                self.show_main_menu()
        except KeyboardInterrupt:
            print("\nGoodbye!")

    def show_main_menu(self):
        menu_actions = {
            "View Upcoming Expenses": self.show_upcoming_expenses,
            "View an Expense": self.show_expense_details,
            "Manage Expenses": self.show_manage_expenses_menu,
            "Manage Cards": self.show_manage_cards_menu,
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
        occurrence = first_occurrence_on_or_after(expense, date.today())
        next_due = occurrence.due_date if occurrence else None
        print()
        print(expense_detail(
            expense, next_due, card_label(expense.card_id, cards)
        ))
        print()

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
