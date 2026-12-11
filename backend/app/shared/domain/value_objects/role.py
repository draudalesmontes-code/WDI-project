"""Account roles shared by identity and application boundaries."""

from enum import Enum


class Role(str, Enum):
    CUSTOMER = "CUSTOMER"
    STAFF = "STAFF"
