"""SQLite-backed server session persistence."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import logging
import secrets
import sqlite3
from typing import Optional

from app.identity.domain.entities.user_identity import UserIdentity, identity_from_row
from app.identity.domain.entities.customer import IdentityInvariantError


class InvalidSession(ValueError):
    """The presented session is absent, malformed, revoked, or expired."""


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _row_value(row: object, key: str, index: int) -> object:
    try:
        return row[key]  # type: ignore[index]
    except (KeyError, IndexError, TypeError):
        return row[index]  # type: ignore[index]


def _utc(value: datetime) -> datetime:
    return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _timestamp(value: datetime) -> str:
    return _utc(value).isoformat()


def create_session(
    connection: sqlite3.Connection,
    user_id: int,
    *,
    previous_token: str | None = None,
    ttl: timedelta = timedelta(hours=8),
    now: Optional[datetime] = None,
) -> str:
    now = now or datetime.now(timezone.utc)
    token = secrets.token_urlsafe(32)
    with connection:
        if previous_token:
            connection.execute("DELETE FROM sessions WHERE id_hash = ?", (_token_hash(previous_token),))
        connection.execute(
            "INSERT INTO sessions (id_hash, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
            (_token_hash(token), user_id, _timestamp(now + ttl), _timestamp(now)),
        )
    return token


def resolve_session(connection: sqlite3.Connection, token: str, *, now: Optional[datetime] = None) -> UserIdentity:
    if not isinstance(token, str) or not token or len(token) > 256:
        raise InvalidSession("invalid session")
    now = _utc(now or datetime.now(timezone.utc))
    row = connection.execute(
        "SELECT u.id AS user_id, u.role, u.customer_id, c.price_level, s.expires_at "
        "FROM sessions s JOIN users u ON u.id = s.user_id "
        "LEFT JOIN customers c ON c.id = u.customer_id WHERE s.id_hash = ?",
        (_token_hash(token),),
    ).fetchone()
    if row is None:
        raise InvalidSession("invalid session")
    try:
        expiry = datetime.fromisoformat(_row_value(row, "expires_at", 4))
        identity = identity_from_row(row)
    except (IdentityInvariantError, KeyError, TypeError, ValueError) as exc:
        logging.getLogger(__name__).warning("Invalid persisted session or customer association")
        raise InvalidSession("invalid session") from exc
    if _utc(expiry) <= now:
        raise InvalidSession("invalid session")
    return identity


def revoke_session(connection: sqlite3.Connection, token: str) -> None:
    if not isinstance(token, str) or not token or len(token) > 256:
        return
    with connection:
        connection.execute("DELETE FROM sessions WHERE id_hash = ?", (_token_hash(token),))


__all__ = ["InvalidSession", "create_session", "resolve_session", "revoke_session"]
