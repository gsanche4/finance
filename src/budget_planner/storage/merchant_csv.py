from pathlib import Path
from uuid import UUID

from budget_planner.domain.merchant import Merchant, ensure_name_is_free
from budget_planner.storage.csv_io import (
    cell,
    line_error,
    parse_field,
    parse_icon_name,
    read_rows,
    write_rows,
)
from budget_planner.storage.entity_list import added, removed, replaced

MERCHANT_COLUMNS = ("id", "name", "icon")
REQUIRED_COLUMNS = ("id", "name")


def parse_merchant_row(row: dict) -> Merchant:
    return Merchant(
        id=parse_field(row, "id", UUID),
        name=cell(row, "name"),
        icon=parse_field(row, "icon", parse_icon_name),
    )


def load_merchants(csv_path) -> list[Merchant]:
    """The saved merchants. A missing file just means none yet."""
    if not Path(csv_path).exists():
        return []

    merchants = []
    seen_ids = set()
    seen_names = set()

    for line_number, row in read_rows(csv_path, REQUIRED_COLUMNS):
        try:
            merchant = parse_merchant_row(row)
        except ValueError as error:
            raise line_error(csv_path, line_number, error) from error

        if merchant.id in seen_ids:
            raise line_error(csv_path, line_number, f"duplicate id {merchant.id}")
        if merchant.name.casefold() in seen_names:
            raise line_error(
                csv_path, line_number, f"duplicate name {merchant.name!r}"
            )
        seen_ids.add(merchant.id)
        seen_names.add(merchant.name.casefold())
        merchants.append(merchant)

    return merchants


def merchant_to_row(merchant: Merchant) -> dict[str, str]:
    return {
        "id": str(merchant.id),
        "name": merchant.name,
        "icon": merchant.icon or "",
    }


def save_merchants(csv_path, merchants: list[Merchant]) -> None:
    write_rows(csv_path, MERCHANT_COLUMNS, (merchant_to_row(m) for m in merchants))


def add_merchant(csv_path, merchant: Merchant) -> None:
    merchants = load_merchants(csv_path)
    ensure_name_is_free(merchants, merchant)
    save_merchants(csv_path, added(merchants, merchant, "merchant"))


def update_merchant(csv_path, merchant: Merchant) -> None:
    """Replace the saved merchant that has the same id (to rename or change its icon)."""
    merchants = load_merchants(csv_path)
    ensure_name_is_free(merchants, merchant)
    save_merchants(csv_path, replaced(merchants, merchant, "merchant"))


def delete_merchant(csv_path, merchant_id: UUID) -> None:
    """Remove the merchant. Move its expenses to another merchant first."""
    merchants = load_merchants(csv_path)
    save_merchants(csv_path, removed(merchants, merchant_id, "merchant"))
