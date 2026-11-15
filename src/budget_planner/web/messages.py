"""Short notices shown once on the next page, like "Confirmed Phone paid"."""

from flask import session


def add_message(text: str, undo_expense_id=None, error: bool = False) -> None:
    """Show `text` on the next page. `undo_expense_id` adds an Undo button."""
    session.setdefault("messages", [])
    session["messages"] = session["messages"] + [{
        "text": text,
        "undo": str(undo_expense_id) if undo_expense_id else None,
        "error": error,
    }]


def pop_messages() -> list[dict]:
    return session.pop("messages", [])
