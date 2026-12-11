"""Read-only catalogue search and customer-safe result projections."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping

from app.catalogue.domain.entities.catalogue_part import CataloguePart
from app.customer_catalogue.presentation.search_result import SearchResult
from app.catalogue.domain.pricing import PriceLevel, format_ex_vat, net_price_cents, stock_status


MAX_QUERY_LENGTH = 100
MAX_RESULTS = 100


class QueryTooLong(ValueError):
    """The submitted search exceeds the supported length."""


class CatalogueUnavailable(RuntimeError):
    """The database has no valid active catalogue snapshot."""


class InvalidCatalogueData(ValueError):
    """A stored catalogue row violates the import invariants."""


def normalize_query(query: str | None, *, max_length: int = MAX_QUERY_LENGTH) -> str:
    normalized = (query or "").strip()
    if len(normalized) > max_length:
        raise QueryTooLong(f"Search query must be {max_length} characters or fewer.")
    return normalized


def _catalogue_part_from_row(row: Mapping[str, object]) -> CataloguePart:
    """Convert a SQLite-shaped boundary record into the typed domain model."""
    try:
        values = {
            "part_number": row["part_number"],
            "description": row["description"],
            "list_price_cents": row["list_price_cents"],
            "stock_quantity": row["stock_quantity"],
        }
        return CataloguePart.from_mapping(values)
    except (KeyError, TypeError, ValueError) as exc:
        raise InvalidCatalogueData("Catalogue part has invalid stored data") from exc


def to_customer_search_result(part: CataloguePart, level: PriceLevel | str) -> SearchResult:
    return SearchResult(
        part_number=str(part.part_number).strip(),
        description=part.description.strip(),
        price=format_ex_vat(net_price_cents(part.list_price_cents, level)),
        stock_status=stock_status(part.stock_quantity),
    )


def _active_snapshot_id(connection: sqlite3.Connection) -> int:
    row = connection.execute(
        "SELECT s.id FROM catalogue_snapshots s JOIN app_state a ON s.id = a.value "
        "WHERE a.key = 'active_snapshot_id'"
    ).fetchone()
    if row is None:
        raise CatalogueUnavailable("No active catalogue snapshot")
    return row[0]


def search_catalogue(
    connection: sqlite3.Connection,
    query: str | None,
    level: PriceLevel | str,
) -> list[SearchResult]:
    normalized = normalize_query(query)
    if not normalized or "\x00" in normalized:
        return []
    PriceLevel(level)
    snapshot_id = _active_snapshot_id(connection)
    escaped = normalized.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    prefix = f"{escaped}%"
    rows = connection.execute(
        """
        SELECT part_number, description, list_price_cents, stock_quantity
          FROM catalogue_parts
         WHERE rowid IN (
               SELECT rowid FROM catalogue_parts
                WHERE snapshot_id = ? AND part_number LIKE ? ESCAPE '\\'
               UNION ALL
               SELECT rowid FROM catalogue_parts
                WHERE snapshot_id = ? AND description LIKE ? ESCAPE '\\'
         )
         ORDER BY part_number COLLATE NOCASE, part_number
         LIMIT ?
        """,
        (snapshot_id, prefix, snapshot_id, prefix, MAX_RESULTS),
    ).fetchall()
    return [to_customer_search_result(_catalogue_part_from_row(row), level) for row in rows]


__all__ = [
    "CatalogueUnavailable",
    "InvalidCatalogueData",
    "MAX_QUERY_LENGTH",
    "MAX_RESULTS",
    "QueryTooLong",
    "PriceLevel",
    "SearchResult",
    "format_ex_vat",
    "net_price_cents",
    "normalize_query",
    "to_customer_search_result",
    "search_catalogue",
    "stock_status",
]
