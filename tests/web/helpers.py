import re
import tempfile
import unittest
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

from budget_planner.storage.merchant_link import link_merchants, load_with_merchants
from budget_planner.web.app import create_app

TODAY = date(2026, 11, 13)   # a Friday

EXPENSES_HEADER = (
    "id,start_date,end_date,frequency,category,merchant,description,"
    "amount,card_id,paid_through,icon,merchant_id\n"
)
PHONE = "11111111-1111-4111-8111-111111111111"
DENTIST = "22222222-2222-4222-8222-222222222222"
GYM = "33333333-3333-4333-8333-333333333333"
LOAN = "44444444-4444-4444-8444-444444444444"

# Phone is next due 12/07, Dentist 11/15, Gym 11/20; the Loan's 11/07 bill is
# tracked and unpaid, so it is overdue. Phone, Dentist and Gym are untracked.
EXPENSES = (
    EXPENSES_HEADER
    + f"{PHONE},2026-01-07,,monthly,utility,Phone Co,Phone bill,35.00,,\n"
    + f"{DENTIST},2026-01-15,,monthly,health,Dentist,,50.00,,\n"
    + f"{GYM},2026-01-20,,monthly,fitness,Gym,Membership,29.99,,\n"
    + f"{LOAN},2026-10-07,,monthly,loan,NJCLASS,Student loan,66.99,,2026-10-07\n"
)
# The current pay window is 11/10 to 11/23 (two paychecks, 14 days apart).
PAYCHECKS = (
    "id,source,check_date,amount\n"
    "a1111111-0000-4000-8000-000000000001,Acme,2026-11-10,1200.00\n"
    "a1111111-0000-4000-8000-000000000002,Acme,2026-11-24,1250.00\n"
)


class WebTestCase(unittest.TestCase):
    """A web app on throwaway data, with the date fixed to TODAY."""

    expenses = EXPENSES
    paychecks = PAYCHECKS
    today = TODAY

    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.directory = Path(temp_dir.name)
        self.expenses_path = self.directory / "expenses.csv"
        self.cards_path = self.directory / "cards.csv"
        self.paychecks_path = self.directory / "paychecks.csv"
        self.expenses_path.write_text(self.expenses, encoding="utf-8")
        self.paychecks_path.write_text(self.paychecks, encoding="utf-8")
        self.cards_path.write_text("id,nickname\n", encoding="utf-8")
        self.merchants_path = self.directory / "merchants.csv"
        link_merchants(self.expenses_path, self.merchants_path)    # as the app does on first load
        self.app = create_app(
            self.expenses_path, self.cards_path, self.paychecks_path,
            today=lambda: self.today, secret_key="test-secret",
        )
        self.client = self.app.test_client()

    def get_page(self, path="/", **kwargs):
        response = self.client.get(path, **kwargs)
        return response, response.get_data(as_text=True)

    def token(self) -> str:
        """The secret token a real page's forms carry for this session."""
        _, html = self.get_page("/expenses")
        return re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)

    def post(self, path, data=None, token="", **kwargs):
        """POST like a form on one of the app's own pages does."""
        form = dict(data or {})
        form["csrf_token"] = token or self.token()
        response = self.client.post(path, data=form, **kwargs)
        return response, response.get_data(as_text=True)

    def load(self):
        """Every expense as the app shows it (merchant names come from merchants.csv)."""
        return load_with_merchants(self.expenses_path, self.merchants_path)

    def saved(self, expense_id: str):
        """The expense as it is now in the file."""
        return next(e for e in self.load() if str(e.id) == expense_id)

    def follow(self, response) -> str:
        """The page a redirect leads to."""
        return self.client.get(response.headers["Location"]).get_data(as_text=True)


class _Tables(HTMLParser):
    """Collects every table's rows; a table inside a cell is its own table."""

    def __init__(self):
        super().__init__()
        self.tables = {}          # id -> list of rows
        self._stack = []          # one [table id, row, cell] per open table

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "table":
            table_id = attrs.get("id", f"table{len(self.tables)}")
            self.tables[table_id] = []
            self._stack.append([table_id, None, None])
        elif not self._stack:
            return
        elif tag == "tr":
            state = self._stack[-1]
            state[1] = {"class": attrs.get("class", ""), "cells": []}
            self.tables[state[0]].append(state[1])
        elif tag in ("td", "th") and self._stack[-1][1] is not None:
            self._stack[-1][2] = []

    def handle_endtag(self, tag):
        if not self._stack:
            return
        state = self._stack[-1]
        if tag in ("td", "th") and state[2] is not None:
            state[1]["cells"].append(" ".join("".join(state[2]).split()))
            state[2] = None
        elif tag == "tr":
            state[1] = None
        elif tag == "table":
            self._stack.pop()

    def handle_data(self, data):
        if self._stack and self._stack[-1][2] is not None:
            self._stack[-1][2].append(data)


def table_rows(html: str, table_id: str) -> list[dict]:
    """The rows of one table as {"class": ..., "cells": [text, ...]}."""
    parser = _Tables()
    parser.feed(html)
    return parser.tables[table_id]


def all_tables(html: str) -> dict:
    parser = _Tables()
    parser.feed(html)
    return parser.tables


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def visible_text(html: str) -> str:
    """The text a person would read, with tags removed and spaces collapsed."""
    parser = _Text()
    parser.feed(html)
    return " ".join(" ".join(parser.parts).split())


class _Form(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values = {}
        self._select = None

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "input" and attrs.get("name") and attrs.get("type") != "hidden":
            self.values[attrs["name"]] = attrs.get("value", "")
        elif tag == "select":
            self._select = attrs.get("name")
            self.values.setdefault(self._select, "")
        elif tag == "option" and self._select and "selected" in attrs:
            self.values[self._select] = attrs.get("value", "")

    def handle_endtag(self, tag):
        if tag == "select":
            self._select = None


def form_values(html: str) -> dict:
    """What a form on the page would show: its inputs and selected options."""
    parser = _Form()
    parser.feed(html)
    return parser.values


def forms(html: str) -> list[dict]:
    """Every form on the page: its method, action and hidden fields."""
    found = []
    for match in re.finditer(r"<form([^>]*)>(.*?)</form>", html, re.S):
        attrs = dict(re.findall(r'(\w[\w-]*)="([^"]*)"', match.group(1)))
        hidden = dict(re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', match.group(2)))
        found.append({"method": attrs.get("method", "get"), "action": attrs.get("action", ""), "hidden": hidden})
    return found
