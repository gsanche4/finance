from dataclasses import replace

from budget_planner.domain.merchant import merchants_for, with_merchant_details
from budget_planner.storage.expense_csv import load_expenses, save_expenses
from budget_planner.storage.merchant_csv import load_merchants, save_merchants


def link_merchants(expenses_path, merchants_path) -> int:
    """Give every expense a merchant record; returns how many were newly linked.

    Safe to run again: expenses that already have a merchant are left alone,
    so a second run changes nothing and returns 0. Merchants are saved first,
    so if the run stops half-way the next run finds them by name and carries on.
    """
    expenses = load_expenses(expenses_path)
    merchants = load_merchants(merchants_path)

    all_merchants, links = merchants_for(expenses, merchants)
    if not links:
        return 0

    save_merchants(merchants_path, all_merchants)
    save_expenses(
        expenses_path,
        [
            replace(expense, merchant_id=links[expense.id])
            if expense.id in links else expense
            for expense in expenses
        ],
    )
    return len(links)


def load_with_merchants(expenses_path, merchants_path):
    """The expenses, linked to merchants and showing the merchant's name and icon.

    Links any expense that has no merchant yet (see link_merchants), so new and
    old files both just work.
    """
    link_merchants(expenses_path, merchants_path)
    return with_merchant_details(
        load_expenses(expenses_path), load_merchants(merchants_path)
    )


def delete_merchant_moving_expenses(
    expenses_path, merchants_path, merchant_id, move_to_id
) -> tuple[int, str | None]:
    """Delete a merchant after moving its expenses to another one.

    Returns (how many expenses moved, the deleted merchant's icon file name,
    which the caller should remove from disk). Raises ValueError, changing
    nothing, if the merchants do not exist or are the same one.
    """
    if merchant_id == move_to_id:
        raise ValueError("choose a different merchant to move the expenses to")
    merchants = load_merchants(merchants_path)
    gone = next((m for m in merchants if m.id == merchant_id), None)
    target = next((m for m in merchants if m.id == move_to_id), None)
    if gone is None:
        raise ValueError(f"no merchant with id {merchant_id}")
    if target is None:
        raise ValueError(f"no merchant with id {move_to_id}")

    expenses = load_expenses(expenses_path)
    moved = [e for e in expenses if e.merchant_id == merchant_id]
    # Expenses first: if this stops half-way they just point at the target.
    save_expenses(expenses_path, [
        replace(e, merchant_id=move_to_id)
        if e.merchant_id == merchant_id else e
        for e in expenses
    ])
    save_merchants(merchants_path, [m for m in merchants if m.id != merchant_id])
    return len(moved), gone.icon
