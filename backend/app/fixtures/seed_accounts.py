"""Seeded development account data and seeding operation."""

import sqlite3
from typing import Sequence

from app.identity.application.authentication import hash_password
from app.shared.domain.value_objects.price_level import PriceLevel
from dataclasses import dataclass


@dataclass(frozen=True)
class SeedAccount:
    email: str
    password: str
    role: str
    customer_name: str | None = None
    price_level: str | None = None


SEEDED_ACCOUNTS: Sequence[SeedAccount] = (
    SeedAccount("bronze@example.com", "bronze-password", "CUSTOMER", "Bronze Garage", "BRONZE"),
    SeedAccount("silver@example.com", "silver-password", "CUSTOMER", "Silver Garage", "SILVER"),
    SeedAccount("gold@example.com", "gold-password", "CUSTOMER", "Gold Garage", "GOLD"),
    SeedAccount("staff@example.com", "staff-development-password", "STAFF"),
)


def seed_accounts(connection: sqlite3.Connection, accounts: Sequence[SeedAccount] = SEEDED_ACCOUNTS) -> None:
    try:
        for account in accounts:
            existing_user = connection.execute(
                "SELECT 1 FROM users WHERE email = ?", (account.email,)
            ).fetchone()
            if existing_user:
                continue
            customer_id = None
            if account.role == "CUSTOMER":
                if not account.customer_name or account.price_level not in {level.value for level in PriceLevel}:
                    raise ValueError("invalid customer seed")
                customer = connection.execute(
                    "SELECT id FROM customers WHERE name = ?", (account.customer_name,)
                ).fetchone()
                if customer:
                    customer_id = customer[0]
                else:
                    cursor = connection.execute(
                        "INSERT INTO customers (name, price_level) VALUES (?, ?)",
                        (account.customer_name, account.price_level),
                    )
                    customer_id = cursor.lastrowid
            connection.execute("INSERT OR IGNORE INTO users (email, password_hash, role, customer_id) VALUES (?, ?, ?, ?)", (account.email, hash_password(account.password), account.role, customer_id))
        connection.commit()
    except Exception:
        connection.rollback()
        raise


__all__ = ["SEEDED_ACCOUNTS", "SeedAccount", "seed_accounts"]
