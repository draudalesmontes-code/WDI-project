"""Validated catalogue part-number value object."""


class PartNumber(str):
    """A non-empty part number retained as a string-compatible value object."""

    def __new__(cls, value: str) -> "PartNumber":
        if not isinstance(value, str):
            raise TypeError("part_number must be a string")
        if not value.strip():
            raise ValueError("part_number must be a non-empty string")
        return str.__new__(cls, value)


__all__ = ["PartNumber"]
