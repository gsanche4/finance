from budget_planner.domain.date_range import DateRange
from budget_planner.domain.summary import CategorySummary
from budget_planner.ui.money_text import dollars
from budget_planner.ui.range_label import range_label

CATEGORY_WIDTH = 20
TOTAL_WIDTH = 12
SHARE_WIDTH = 8
TABLE_WIDTH = CATEGORY_WIDTH + TOTAL_WIDTH + SHARE_WIDTH + 2


def _fit(text: str, width: int) -> str:
    return text if len(text) <= width else text[:width - 1] + "…"


def category_summary_table(
    summary: CategorySummary, date_range: DateRange
) -> str:
    title = f"Spending by category: {range_label(date_range)}"
    if not summary.categories:
        return f"{title}\nNo expenses in this period."

    lines = [
        title,
        f"{'Category':<{CATEGORY_WIDTH}} {'Total':>{TOTAL_WIDTH}} "
        f"{'Share':>{SHARE_WIDTH}}",
        "-" * TABLE_WIDTH,
    ]
    for item in summary.categories:
        lines.append(
            f"{_fit(item.category, CATEGORY_WIDTH):<{CATEGORY_WIDTH}} "
            f"{dollars(item.total):>{TOTAL_WIDTH}} "
            f"{f'{item.share:.1f}%':>{SHARE_WIDTH}}"
        )
    lines.append("-" * TABLE_WIDTH)
    lines.append(
        f"{'Total':<{CATEGORY_WIDTH}} "
        f"{dollars(summary.grand_total):>{TOTAL_WIDTH}} "
        f"{'':>{SHARE_WIDTH}}".rstrip()
    )
    return "\n".join(lines)
