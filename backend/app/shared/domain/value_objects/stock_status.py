"""Customer-visible stock state."""

from enum import Enum


class StockStatus(str, Enum):
    IN_STOCK = "In stock"
    OUT_OF_STOCK = "Out of stock"

    @classmethod
    def from_quantity(cls, quantity: int) -> "StockStatus":
        if not isinstance(quantity, int) or isinstance(quantity, bool):
            raise TypeError("stock quantity must be an integer")
        if quantity < 0:
            raise ValueError("stock quantity cannot be negative")
        return cls.IN_STOCK if quantity > 0 else cls.OUT_OF_STOCK
