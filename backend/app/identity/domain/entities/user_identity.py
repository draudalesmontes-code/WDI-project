"""Validated user identity entity."""

from dataclasses import dataclass
from typing import Optional

from app.shared.domain.value_objects.price_level import PriceLevel
from app.shared.domain.value_objects.role import Role
from .customer import Customer, IdentityInvariantError


@dataclass(frozen=True)
class UserIdentity:
    user_id: int
    role: Role
    customer: Optional[Customer] = None

    def __post_init__(self) -> None:
        if not isinstance(self.user_id, int) or isinstance(self.user_id, bool) or self.user_id <= 0:
            raise IdentityInvariantError("user_id must be a positive integer")
        if not isinstance(self.role, Role):
            try:
                object.__setattr__(self, "role", Role(str(self.role).upper()))
            except (TypeError, ValueError) as exc:
                raise IdentityInvariantError("invalid user role") from exc
        if self.role is Role.CUSTOMER and self.customer is None:
            raise IdentityInvariantError("customer users require a customer association")
        if self.role is Role.STAFF and self.customer is not None:
            raise IdentityInvariantError("staff users cannot have a customer association")

    @property
    def customer_id(self) -> Optional[int]:
        return self.customer.customer_id if self.customer else None

    @property
    def price_level(self) -> Optional[PriceLevel]:
        return self.customer.price_level if self.customer else None


def _identity_field(row: object, key: str, index: int) -> object:
    try:
        return row[key]  # type: ignore[index]
    except (KeyError, IndexError, TypeError):
        try:
            return row[index]  # type: ignore[index]
        except (IndexError, TypeError, KeyError):
            return getattr(row, key)


def _customer_association(customer_id: object, price_level: object) -> Customer | None:
    if customer_id is None and price_level is None:
        return None
    if customer_id is None or price_level is None:
        raise IdentityInvariantError("incomplete customer association")
    return Customer(int(customer_id), PriceLevel(str(price_level).upper()))


def identity_from_row(row: object) -> UserIdentity:
    """Build an identity from a sqlite row at the infrastructure boundary."""
    role = Role(str(_identity_field(row, "role", 1)).upper())
    customer = _customer_association(
        _identity_field(row, "customer_id", 2), _identity_field(row, "price_level", 3)
    )
    return UserIdentity(int(_identity_field(row, "user_id", 0)), role, customer)


__all__ = [
    "Customer",
    "IdentityInvariantError",
    "UserIdentity",
    "identity_from_row",
]
