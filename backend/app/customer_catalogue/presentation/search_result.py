"""Customer-facing search read model; it is not a domain entity."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SearchResult:
    part_number: str
    description: str
    price: str
    stock_status: str
