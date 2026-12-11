"""Customer pricing and stock presentation rules."""

from app.shared.domain.value_objects.money import Money
from app.shared.domain.value_objects.price_level import PriceLevel
from app.shared.domain.value_objects.stock_status import StockStatus


_DISCOUNTS = {PriceLevel.BRONZE: 10, PriceLevel.SILVER: 15, PriceLevel.GOLD: 20}


def net_price_cents(list_price_cents: int, level: PriceLevel | str) -> int:
    if not isinstance(list_price_cents, int) or isinstance(list_price_cents, bool):
        raise TypeError("list_price_cents must be an integer")
    if list_price_cents < 0:
        raise ValueError("list_price_cents cannot be negative")
    try:
        discount_percent = _DISCOUNTS[PriceLevel(level)]
    except (TypeError, ValueError, KeyError) as exc:
        raise ValueError("Unknown price level") from exc
    net_hundredths_of_cent = list_price_cents * (100 - discount_percent)
    # Add half a cent before truncating to round ties up.
    return (net_hundredths_of_cent + 50) // 100


def format_ex_vat(cents: int) -> str:
    if not isinstance(cents, int) or isinstance(cents, bool) or cents < 0:
        raise ValueError("cents must be a non-negative integer")
    return Money(cents).format_ex_vat()


def stock_status(quantity: int) -> str:
    try:
        return StockStatus.from_quantity(quantity).value
    except (TypeError, ValueError) as exc:
        raise ValueError("stock quantity must be a non-negative integer") from exc


__all__ = ["PriceLevel", "format_ex_vat", "net_price_cents", "stock_status"]
