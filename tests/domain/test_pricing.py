"""P0 domain contracts for customer pricing and stock presentation."""

import pytest

from app.catalogue.domain.pricing import (
    format_ex_vat,
    net_price_cents,
    stock_status,
)
from app.shared.domain.value_objects.price_level import PriceLevel


@pytest.mark.parametrize(
    ("level", "expected_cents"),
    [
        (PriceLevel.BRONZE, 900),
        (PriceLevel.SILVER, 850),
        (PriceLevel.GOLD, 800),
    ],
)
def test_discount_levels_are_applied_ex_vat(level, expected_cents):
    """CAT-DOM-01 / BR-001..004 / INV-003."""
    assert net_price_cents(1000, level) == expected_cents


@pytest.mark.parametrize(
    ("list_price_cents", "level", "expected_cents"),
    [
        (1, PriceLevel.BRONZE, 1),       # 0.9 cents rounds to 1
        (5, PriceLevel.SILVER, 4),       # 4.25 cents rounds down
        (15, PriceLevel.GOLD, 12),       # 12 cents is exact
        (25, PriceLevel.SILVER, 21),     # 21.25 cents rounds down
        (35, PriceLevel.GOLD, 28),        # 28 cents is exact
        (50, PriceLevel.BRONZE, 45),      # nearest-cent boundary remains exact
    ],
)
def test_discount_uses_integer_cent_nearest_rounding(
    list_price_cents, level, expected_cents
):
    """CAT-DOM-01 / NFR-005 / ADR-003."""
    assert net_price_cents(list_price_cents, level) == expected_cents


@pytest.mark.parametrize("level", list(PriceLevel))
def test_net_price_never_exceeds_non_negative_list_price(level):
    """CAT-DOM-02 / INV-003."""
    for list_price_cents in (0, 1, 99, 10_000):
        assert 0 <= net_price_cents(list_price_cents, level) <= list_price_cents


@pytest.mark.parametrize("invalid_level", ["bronze", "PLATINUM", None, 10])
def test_invalid_price_level_is_rejected(invalid_level):
    """CAT-DOM-02 / INV-001."""
    with pytest.raises((ValueError, TypeError)):
        net_price_cents(1000, invalid_level)


@pytest.mark.parametrize("invalid_cents", [-1, -100])
def test_negative_list_price_is_rejected(invalid_cents):
    """CAT-DOM-02 / INV-004."""
    with pytest.raises(ValueError):
        net_price_cents(invalid_cents, PriceLevel.BRONZE)


@pytest.mark.parametrize(
    ("cents", "expected"),
    [(0, "0.00 ex VAT"), (1, "0.01 ex VAT"), (1234, "12.34 ex VAT")],
)
def test_ex_vat_amounts_are_formatted_to_exactly_two_decimals(cents, expected):
    """UC-CAT-AC-01 / BR-004 / NFR-005."""
    assert format_ex_vat(cents) == expected


@pytest.mark.parametrize(
    ("quantity", "expected"), [(0, "Out of stock"), (1, "In stock"), (99, "In stock")]
)
def test_stock_status_exposes_only_zero_or_positive_label(quantity, expected):
    """UC-CAT-AC-03 / BR-008."""
    assert stock_status(quantity) == expected


def test_negative_stock_is_rejected():
    """CAT-DOM-02 / INV-004..005."""
    with pytest.raises(ValueError):
        stock_status(-1)
