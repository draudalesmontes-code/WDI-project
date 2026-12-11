"""Server-controlled customer identity entity."""

from dataclasses import dataclass

from app.shared.domain.value_objects.price_level import PriceLevel


class IdentityInvariantError(ValueError):
    """Raised when persisted identity data cannot form a valid context."""


@dataclass(frozen=True)
class Customer:
    customer_id: int
    price_level: PriceLevel

    def __post_init__(self) -> None:
        if not isinstance(self.customer_id, int) or isinstance(self.customer_id, bool):
            raise IdentityInvariantError("customer_id must be an integer")
        if self.customer_id <= 0:
            raise IdentityInvariantError("customer_id must be positive")
        if not isinstance(self.price_level, PriceLevel):
            try:
                level = PriceLevel(str(self.price_level).upper())
            except (TypeError, ValueError) as exc:
                raise IdentityInvariantError("invalid customer price level") from exc
            object.__setattr__(self, "price_level", level)


__all__ = ["Customer", "IdentityInvariantError"]
