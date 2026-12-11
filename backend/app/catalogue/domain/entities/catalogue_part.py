"""Typed catalogue part domain entity and boundary adapter."""

from collections.abc import Mapping
from dataclasses import dataclass

from ..value_objects.part_number import PartNumber


@dataclass(frozen=True, slots=True)
class CataloguePart:
    part_number: PartNumber | str
    description: str
    list_price_cents: int
    stock_quantity: int

    def __post_init__(self) -> None:
        if not isinstance(self.part_number, PartNumber):
            object.__setattr__(self, "part_number", PartNumber(self.part_number))
        if not isinstance(self.description, str) or not self.description.strip():
            raise ValueError("description must be a non-empty string")
        if not isinstance(self.list_price_cents, int) or isinstance(self.list_price_cents, bool):
            raise TypeError("list_price_cents must be an integer")
        if self.list_price_cents < 0:
            raise ValueError("list_price_cents cannot be negative")
        if not isinstance(self.stock_quantity, int) or isinstance(self.stock_quantity, bool):
            raise TypeError("stock_quantity must be an integer")
        if self.stock_quantity < 0:
            raise ValueError("stock_quantity cannot be negative")

    @classmethod
    def from_mapping(cls, values: Mapping[str, object]) -> "CataloguePart":
        """Narrow a CSV/SQLite-shaped record at the domain boundary."""
        if not isinstance(values, Mapping):
            raise TypeError("catalogue part must be a mapping")
        part_number = values.get("part_number")
        description = values.get("description")
        list_price_cents = values.get("list_price_cents")
        stock_quantity = values.get("stock_quantity")
        if not isinstance(part_number, str):
            raise TypeError("part_number must be a string")
        if not isinstance(description, str):
            raise TypeError("description must be a string")
        if not isinstance(list_price_cents, int) or isinstance(list_price_cents, bool):
            raise TypeError("list_price_cents must be an integer")
        if not isinstance(stock_quantity, int) or isinstance(stock_quantity, bool):
            raise TypeError("stock_quantity must be an integer")
        return cls(PartNumber(part_number), description, list_price_cents, stock_quantity)

    def __getitem__(self, field: str) -> object:
        """Compatibility access for callers that previously received mappings."""
        if field in {"part_number", "description", "list_price_cents", "stock_quantity"}:
            return getattr(self, field)
        raise KeyError(field)
