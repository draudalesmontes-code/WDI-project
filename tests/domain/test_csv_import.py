"""P0 domain contracts for CSV row validation and duplicate resolution."""

import pytest

from app.domain.csv_import import parse_csv, resolve_duplicates


HEADER = "part_number,description,list_price,stock"


def _csv(*rows):
    return "\n".join((HEADER, *rows)) + "\n"


def test_required_fields_and_numeric_values_are_validated_per_row():
    """UC-CSV-D-01 / UC-CSV-AC-02 / BR-006 / INV-004..005."""
    preview = parse_csv(
        _csv(
            "BRK-1001,Brake pad,12.50,4",
            "BRK-1002,,12.50,4",
            "BRK-1003,Oil filter,,4",
            "BRK-1004,Air filter,not-a-number,4",
            "BRK-1005,Coolant,12.50,-1",
        )
    )

    assert [row.part_number for row in preview.accepted_rows] == ["BRK-1001"]
    assert [row.row_number for row in preview.rejected_rows] == [3, 4, 5, 6]
    assert all(row.reason for row in preview.rejected_rows)


def test_invalid_rows_are_excluded_while_valid_rows_survive():
    """UC-CSV-D-01 / REQ-002 / INV-005."""
    preview = parse_csv(
        _csv("GOOD-1,Valid part,1.00,1", "BAD-1,Missing price,,1")
    )

    assert [row.part_number for row in preview.accepted_rows] == ["GOOD-1"]
    assert all(row.part_number != "BAD-1" for row in preview.accepted_rows)


def test_last_valid_duplicate_wins_and_each_duplicate_emits_a_warning():
    """UC-CSV-D-01 / UC-CSV-AC-03 / BR-007."""
    preview = parse_csv(
        _csv(
            "BRK-1042,First,10.00,1",
            "BRK-1042,Second,12.00,2",
            "BRK-1042,Invalid later,,3",
        )
    )

    resolved = resolve_duplicates(preview.accepted_rows)

    assert resolved.effective_rows["BRK-1042"].description == "Second"
    assert resolved.effective_rows["BRK-1042"].list_price_cents == 1200
    assert len(resolved.warnings) == 2
    assert all("BRK-1042" in warning.message for warning in resolved.warnings)
    assert any(row.row_number == 4 for row in preview.rejected_rows)


def test_missing_required_headers_are_rejected_as_input_errors():
    """UC-CSV-D-01 / REQ-001 / BR-006."""
    with pytest.raises(ValueError, match="list_price"):
        parse_csv("part_number,description,stock\nBRK-1,Part,1\n")


@pytest.mark.parametrize(
    "row",
    [
        ",Description,1.00,1",
        "PART-1,,1.00,1",
        "PART-1,Description,-0.01,1",
        "PART-1,Description,1.00,not-an-integer",
    ],
)
def test_invalid_part_fields_cannot_produce_an_effective_part(row):
    """UC-CSV-D-01 / INV-004..005."""
    preview = parse_csv(_csv(row))

    assert preview.accepted_rows == []
    assert len(preview.rejected_rows) == 1
