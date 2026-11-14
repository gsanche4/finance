from datetime import date

from budget_planner.domain.expense import Expense
from budget_planner.domain.money import Money
from budget_planner.domain.payment_frequency import PaymentFrequency


def _create_expense(**kwargs) -> Expense:
    defaults = {
        "start_date": date(2024, 6, 1),
        "end_date": None,
        "frequency": PaymentFrequency.MONTHLY,
        "category": "Utility",
        "merchant": "ABC Company",
        "description": "Phone Bill",
        "amount": Money.from_str("20.99"),
    }
    defaults.update(kwargs)
    return Expense(**defaults)
