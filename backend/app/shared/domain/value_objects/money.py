"""Non-negative monetary amounts represented as integer cents."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Money:
    cents: int

    def __post_init__(self) -> None:
        if not isinstance(self.cents, int) or isinstance(self.cents, bool):
            raise TypeError("cents must be an integer")
        if self.cents < 0:
            raise ValueError("cents cannot be negative")

    def format_ex_vat(self) -> str:
        return f"{self.cents // 100}.{self.cents % 100:02d} ex VAT"
