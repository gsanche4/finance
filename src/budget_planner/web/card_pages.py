"""The Cards pages: list and add, rename, delete."""

from dataclasses import replace
from uuid import UUID

from flask import Flask, abort, redirect, render_template, request, url_for

from budget_planner.domain.card import Card
from budget_planner.storage.card_csv import add_card, delete_card, update_card
from budget_planner.storage.expense_csv import unassign_card
from budget_planner.web.cards import card_rows, check_nickname
from budget_planner.web.messages import add_message
from budget_planner.web.pages import _cards, _config, _expenses, _guarded, _write_to


def _find_card(card_id: UUID) -> Card:
    for card in _cards():
        if card.id == card_id:
            return card
    abort(404)


def register_card_pages(app: Flask) -> None:
    def _list_page(errors=None, values=None, status=200):
        return render_template(
            "cards.html", rows=card_rows(_cards(), _expenses()),
            errors=errors or {}, values=values or {"nickname": ""},
        ), status

    @app.route("/cards", methods=["GET", "POST"])
    def cards():
        if request.method == "GET":
            return _list_page()
        nickname, problem = check_nickname(request.form.get("nickname", ""), _cards())
        if problem:
            return _list_page({"nickname": problem}, {"nickname": nickname}, 400)
        _write_to("CARDS_PATH", add_card, Card(nickname=nickname))
        add_message(f"Added card {nickname}.")
        return redirect(url_for("cards"))

    @app.route("/cards/<uuid:card_id>", methods=["GET", "POST"])
    def card_edit(card_id):
        card = _find_card(card_id)
        if request.method == "GET":
            return render_template(
                "card_form.html", card=card, values={"nickname": card.nickname}, errors={}
            )
        nickname, problem = check_nickname(
            request.form.get("nickname", ""), _cards(), card_id
        )
        if problem:
            return render_template(
                "card_form.html", card=card, errors={"nickname": problem},
                values={"nickname": request.form.get("nickname", "")},
            ), 400
        _write_to("CARDS_PATH", update_card, replace(card, nickname=nickname))
        add_message(f"Saved card {nickname}.")
        return redirect(url_for("cards"))

    @app.route("/cards/<uuid:card_id>/delete", methods=["GET", "POST"])
    def card_delete(card_id):
        card = _find_card(card_id)
        count = sum(1 for e in _expenses() if e.card_id == card_id)
        if request.method == "GET":
            return render_template("card_delete.html", card=card, count=count)
        # Clear the card from its expenses first, so none points at a missing card.
        cleared = _guarded(lambda: unassign_card(_config("CSV_PATH"), card_id))
        _write_to("CARDS_PATH", delete_card, card_id)
        add_message(
            f"Deleted card {card.nickname}. "
            f"{cleared} expense{'s' if cleared != 1 else ''} now ha{'ve' if cleared != 1 else 's'} no card."
        )
        return redirect(url_for("cards"))
