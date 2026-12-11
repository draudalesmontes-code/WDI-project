"""Immutable schema policy for catalogue CSV imports."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CsvSchema:
    required_headers: tuple[str, ...] = ("part_number", "description", "list_price", "stock")
    allow_extra_columns: bool = True
    # SQLite stores catalogue prices (in cents) and stock as signed integers.
    max_integer: int = (1 << 63) - 1


DEFAULT_CSV_SCHEMA = CsvSchema()

__all__ = ["CsvSchema", "DEFAULT_CSV_SCHEMA"]
