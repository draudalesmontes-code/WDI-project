"""Customer pricing entitlement shared by identity and catalogue."""

from enum import Enum


class PriceLevel(str, Enum):
    BRONZE = "BRONZE"
    SILVER = "SILVER"
    GOLD = "GOLD"
