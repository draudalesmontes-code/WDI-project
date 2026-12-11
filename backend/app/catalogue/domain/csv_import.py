"""Pure CSV validation and duplicate resolution for catalogue imports."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Iterable, Mapping

from app.shared.domain.value_objects.csv_schema import DEFAULT_CSV_SCHEMA, CsvSchema

REQUIRED_HEADERS = DEFAULT_CSV_SCHEMA.required_headers


@dataclass(frozen=True)
class AcceptedRow:
    row_number: int
    part_number: str
    description: str
    list_price_cents: int
    stock_quantity: int
    duplicate_warning: str | None = None


@dataclass(frozen=True)
class RejectedRow:
    row_number: int
    part_number: str
    reason: str
    duplicate_warning: str | None = None


@dataclass(frozen=True)
class DuplicateWarning:
    part_number: str
    row_number: int
    winning_row_number: int
    message: str


@dataclass(frozen=True)
class ImportPreview:
    accepted_rows: list[AcceptedRow]
    rejected_rows: list[RejectedRow]


@dataclass(frozen=True)
class DuplicateResolution:
    effective_rows: dict[str, AcceptedRow]
    warnings: list[DuplicateWarning]


def _as_text(csv_text: str | bytes) -> str:
    if isinstance(csv_text, bytes):
        try:
            return csv_text.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("CSV must be valid UTF-8") from exc
    if not isinstance(csv_text, str):
        raise TypeError("CSV input must be text or bytes")
    return csv_text


def _parse_cents(value: str, max_integer: int) -> int:
    value = value.strip()
    if not value:
        raise ValueError("list_price is required")
    try:
        amount = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("list_price must be a number") from exc
    if not amount.is_finite() or amount < 0:
        raise ValueError("list_price must be non-negative")
    if amount.as_tuple().exponent < -2:
        raise ValueError("list_price must have at most two decimal places")
    if amount > Decimal(max_integer) / 100:
        raise ValueError("list_price exceeds the supported storage range")
    return int(amount * 100)


def _parse_stock(value: str, max_integer: int) -> int:
    value = value.strip()
    if not value:
        raise ValueError("stock is required")
    try:
        stock = int(value)
    except ValueError as exc:
        raise ValueError("stock must be an integer") from exc
    if stock < 0:
        raise ValueError("stock must be non-negative")
    if stock > max_integer:
        raise ValueError("stock exceeds the supported storage range")
    return stock


def _validated_reader(csv_text: str | bytes, schema: CsvSchema) -> csv.DictReader:
    reader = csv.DictReader(io.StringIO(_as_text(csv_text), newline=""), strict=True)
    if reader.fieldnames is None:
        raise ValueError("CSV is missing required headers: " + ", ".join(schema.required_headers))
    headers = [header.strip() if header is not None else "" for header in reader.fieldnames]
    if len(set(headers)) != len(headers):
        raise ValueError("CSV contains duplicate headers")
    reader.fieldnames = headers
    missing = [header for header in schema.required_headers if header not in headers]
    if missing:
        raise ValueError("CSV is missing required headers: " + ", ".join(missing))
    if not schema.allow_extra_columns:
        extra = [header for header in headers if header not in schema.required_headers]
        if extra:
            raise ValueError("CSV has unexpected headers: " + ", ".join(extra))
    return reader


def _validate_part_row(
    raw_row: Mapping[str, str | None],
    row_number: int,
    part_number: str,
    duplicate_warning: str | None,
    max_integer: int,
) -> AcceptedRow:
    description = (raw_row.get("description") or "").strip()
    if not part_number:
        raise ValueError("part_number is required")
    if not description:
        raise ValueError("description is required")
    if None in raw_row:
        raise ValueError("row contains more fields than the CSV header")
    list_price_cents = _parse_cents(raw_row.get("list_price") or "", max_integer)
    stock_quantity = _parse_stock(raw_row.get("stock") or "", max_integer)
    return AcceptedRow(row_number, part_number, description, list_price_cents, stock_quantity, duplicate_warning)


def _parse_csv(
    csv_text: str | bytes,
    schema: CsvSchema = DEFAULT_CSV_SCHEMA,
    *,
    max_rows: int | None = None,
) -> ImportPreview:
    """Validate every CSV row, retaining valid rows when another row fails."""
    if not isinstance(schema, CsvSchema):
        raise TypeError("schema must be a CsvSchema")
    reader = _validated_reader(csv_text, schema)
    accepted: list[AcceptedRow] = []
    rejected: list[RejectedRow] = []
    seen_part_numbers: dict[str, int] = {}
    for row_number, raw_row in enumerate(reader, start=2):
        if max_rows is not None and row_number - 1 > max_rows:
            raise ValueError(f"CSV exceeds the maximum of {max_rows} data rows")
        part_number = (raw_row.get("part_number") or "").strip()
        duplicate_warning = None
        if part_number in seen_part_numbers:
            duplicate_warning = (
                f"Duplicate {part_number}: row {row_number} repeats row "
                f"{seen_part_numbers[part_number]}"
            )
        elif part_number:
            seen_part_numbers[part_number] = row_number
        try:
            accepted.append(
                _validate_part_row(raw_row, row_number, part_number, duplicate_warning, schema.max_integer)
            )
        except ValueError as exc:
            rejected.append(RejectedRow(row_number, part_number, str(exc), duplicate_warning))
    return ImportPreview(accepted, rejected)


def parse_csv(
    csv_text: str | bytes,
    schema: CsvSchema = DEFAULT_CSV_SCHEMA,
    *,
    max_rows: int | None = None,
) -> ImportPreview:
    """Convert parser failures into safe file-validation errors."""
    try:
        return _parse_csv(csv_text, schema, max_rows=max_rows)
    except csv.Error as exc:
        raise ValueError("CSV contains an oversized field or malformed quoting") from exc


def resolve_duplicates(accepted_rows: Iterable[AcceptedRow]) -> DuplicateResolution:
    """Select the last valid row for each part and warn on superseded occurrences."""
    effective: dict[str, AcceptedRow] = {}
    warnings: list[DuplicateWarning] = []
    for row in accepted_rows:
        previous = effective.get(row.part_number)
        if previous is not None:
            warnings.extend(
                (
                    DuplicateWarning(
                        previous.part_number,
                        previous.row_number,
                        row.row_number,
                        f"Duplicate {row.part_number}: row {previous.row_number} is superseded by row {row.row_number}",
                    ),
                    DuplicateWarning(
                        row.part_number,
                        row.row_number,
                        row.row_number,
                        f"Duplicate {row.part_number}: row {row.row_number} supersedes row {previous.row_number}",
                    ),
                )
            )
        effective[row.part_number] = row
    return DuplicateResolution(effective, warnings)


__all__ = [
    "AcceptedRow",
    "DuplicateResolution",
    "DuplicateWarning",
    "ImportPreview",
    "REQUIRED_HEADERS",
    "RejectedRow",
    "parse_csv",
    "resolve_duplicates",
]
