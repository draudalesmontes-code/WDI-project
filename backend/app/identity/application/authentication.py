"""Password authentication and role guards for identity workflows."""

import hashlib
import hmac
import logging
import secrets
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from app.identity.domain.entities.customer import IdentityInvariantError
from app.identity.domain.entities.user_identity import UserIdentity, identity_from_row
from app.identity.infrastructure.sessions import (
    InvalidSession,
    create_session,
    resolve_session,
    revoke_session,
)
from app.shared.domain.value_objects.role import Role

PASSWORD_SCHEME = "pbkdf2:sha256"
DEFAULT_PASSWORD_ITERATIONS = 600_000
SESSION_COOKIE_NAME = "session"


class AuthenticationError(ValueError):
    """A generic authentication failure; callers must not expose its detail."""


class AuthorizationError(PermissionError):
    """The authenticated identity has the wrong role or invalid context."""


@dataclass(frozen=True)
class AuthenticatedSession:
    token: str
    identity: UserIdentity
    expires_at: datetime


def hash_password(password: str, *, iterations: int = DEFAULT_PASSWORD_ITERATIONS) -> str:
    if not isinstance(password, str) or not password:
        raise ValueError("password must be a non-empty string")
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), iterations)
    return f"{PASSWORD_SCHEME}:{iterations}${salt}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, salt, encoded = stored_hash.split("$", 2)
        parts = scheme.split(":")
        if len(parts) != 3 or ":".join(parts[:2]) != PASSWORD_SCHEME or not parts[2].isdigit():
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(parts[2]))
        return hmac.compare_digest(digest.hex(), encoded)
    except (AttributeError, OverflowError, TypeError, ValueError):
        return False


# Unknown accounts still incur the same password-verification cost.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(32))


def _row_value(row: object, key: str, index: int) -> object:
    try:
        return row[key]  # type: ignore[index]
    except (KeyError, IndexError, TypeError):
        return row[index]  # type: ignore[index]


def authenticate_user(
    connection: sqlite3.Connection,
    email: str,
    password: str,
    *,
    required_role: Role | None = None,
    previous_token: str | None = None,
    ttl: timedelta = timedelta(hours=8),
    now: datetime | None = None,
) -> AuthenticatedSession:
    """Verify credentials and the portal's role before creating or rotating a session."""
    if not isinstance(email, str) or not email.strip() or not isinstance(password, str) or not password:
        raise AuthenticationError("invalid credentials")
    row = connection.execute(
        "SELECT u.id AS user_id, u.role, u.customer_id, c.price_level, u.password_hash "
        "FROM users u LEFT JOIN customers c ON c.id = u.customer_id WHERE lower(u.email) = lower(?)",
        (email.strip(),),
    ).fetchone()
    stored_hash = _row_value(row, "password_hash", 4) if row is not None else _DUMMY_HASH
    password_matches = verify_password(password, stored_hash)
    if row is None or not password_matches:
        raise AuthenticationError("invalid credentials")
    try:
        identity = identity_from_row(row)
    except (IdentityInvariantError, KeyError, TypeError, ValueError) as exc:
        logging.getLogger(__name__).warning("Invalid persisted user identity during login")
        raise AuthenticationError("invalid credentials") from exc
    if required_role is not None and identity.role is not required_role:
        raise AuthenticationError("invalid credentials")
    now = now or datetime.now(UTC)
    token = create_session(connection, identity.user_id, previous_token=previous_token, ttl=ttl, now=now)
    expiry = now + ttl
    return AuthenticatedSession(token, identity, expiry)


def customer_required(identity: UserIdentity | None) -> UserIdentity:
    if identity is None or identity.role is not Role.CUSTOMER or identity.customer is None:
        raise AuthorizationError("customer access required")
    return identity


def staff_required(identity: UserIdentity | None) -> UserIdentity:
    if identity is None or identity.role is not Role.STAFF or identity.customer is not None:
        raise AuthorizationError("staff access required")
    return identity


__all__ = [
    "DEFAULT_PASSWORD_ITERATIONS",
    "PASSWORD_SCHEME",
    "SESSION_COOKIE_NAME",
    "AuthenticatedSession",
    "AuthenticationError",
    "AuthorizationError",
    "InvalidSession",
    "authenticate_user",
    "create_session",
    "customer_required",
    "hash_password",
    "resolve_session",
    "revoke_session",
    "staff_required",
    "verify_password",
]
