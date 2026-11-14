from budget_planner.domain.money import Money


def dollars(amount: Money) -> str:
    """"$1,234.50", or "-$12.00" when the amount is negative."""
    sign = "-" if amount.amount < 0 else ""
    return f"{sign}${abs(amount.amount):,.2f}"
