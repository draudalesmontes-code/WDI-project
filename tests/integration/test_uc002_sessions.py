"""UC-002 identity/session integration against committed SQLite state."""

import hashlib
import sqlite3
from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest
from app.db import connect, initialize
from app.identity.application.authentication import (
    AuthenticationError,
    authenticate_user,
)
from app.identity.infrastructure.sessions import (
    InvalidSession,
    create_session,
    resolve_session,
    revoke_session,
)


@pytest.fixture
def database(tmp_path):
    with closing(connect(tmp_path / "sessions.sqlite3")) as db:
        initialize(db)
        yield db


def test_login_persists_only_token_hash_and_seeded_identity(database):
    result = authenticate_user(database, " BRONZE@example.com ", "bronze-password")
    row = database.execute("SELECT id_hash, user_id FROM sessions").fetchone()
    assert row["id_hash"] == hashlib.sha256(result.token.encode()).hexdigest()
    assert row["id_hash"] != result.token
    assert row["user_id"] == result.identity.user_id
    assert resolve_session(database, result.token).price_level.value == "BRONZE"


def test_rotation_revokes_previous_token_but_preserves_other_sessions(database):
    first = authenticate_user(database, "bronze@example.com", "bronze-password")
    other = authenticate_user(database, "gold@example.com", "gold-password")
    rotated = authenticate_user(database, "bronze@example.com", "bronze-password", previous_token=first.token)
    with pytest.raises(InvalidSession):
        resolve_session(database, first.token)
    assert resolve_session(database, rotated.token).customer_id == first.identity.customer_id
    assert resolve_session(database, other.token).price_level.value == "GOLD"
    revoke_session(database, rotated.token)
    with pytest.raises(InvalidSession):
        resolve_session(database, rotated.token)
    assert resolve_session(database, other.token).user_id == other.identity.user_id


def test_session_expiry_boundary_and_unknown_token(database):
    user_id = database.execute("SELECT id FROM users WHERE email='silver@example.com'").fetchone()[0]
    now = datetime(2026, 12, 11, 12, tzinfo=UTC)
    token = create_session(database, user_id, ttl=timedelta(seconds=30), now=now)
    assert resolve_session(database, token, now=now + timedelta(seconds=29)).user_id == user_id
    for candidate, clock in [(token, now + timedelta(seconds=30)), ("forged-token", now)]:
        with pytest.raises(InvalidSession):
            resolve_session(database, candidate, now=clock)


def test_failed_rotation_rolls_back_old_token_deletion(database):
    result = authenticate_user(database, "bronze@example.com", "bronze-password")
    database.execute("CREATE TRIGGER reject_session BEFORE INSERT ON sessions BEGIN SELECT RAISE(ABORT, 'test failure'); END")
    database.commit()
    with pytest.raises(sqlite3.IntegrityError):
        authenticate_user(database, "bronze@example.com", "bronze-password", previous_token=result.token)
    assert resolve_session(database, result.token).user_id == result.identity.user_id
    assert database.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1


def test_invalid_credentials_do_not_write_session(database):
    with pytest.raises(AuthenticationError):
        authenticate_user(database, "bronze@example.com", "wrong-password")
    assert database.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0


def test_staff_rotation_expiry_and_revocation_preserve_independent_customer(database):
    customer = authenticate_user(database, "gold@example.com", "gold-password")
    staff = authenticate_user(database, "staff@example.com", "staff-development-password")
    now = datetime.now(UTC)
    rotated = authenticate_user(database, "staff@example.com", "staff-development-password",
                                previous_token=staff.token, now=now)
    assert rotated.token != staff.token
    row = database.execute("SELECT id_hash FROM sessions WHERE user_id = ?", (staff.identity.user_id,)).fetchone()
    assert row["id_hash"] == hashlib.sha256(rotated.token.encode()).hexdigest()
    identity = resolve_session(database, rotated.token, now=now)
    assert identity.role.value == "STAFF" and identity.customer is None
    with pytest.raises(InvalidSession):
        resolve_session(database, staff.token)
    with pytest.raises(InvalidSession):
        resolve_session(database, rotated.token, now=rotated.expires_at)
    revoke_session(database, rotated.token)
    with pytest.raises(InvalidSession):
        resolve_session(database, rotated.token, now=now)
    assert resolve_session(database, customer.token) == customer.identity
