"""Container settings for a persistent, single-worker demonstration app."""

import os
import secrets
from pathlib import Path

from flask import Flask

from app import create_app


def _session_secret(data_directory: Path) -> str:
    configured = os.environ.get("BALLYKEEL_SECRET_KEY")
    if configured:
        return configured
    secret_file = data_directory / ".session-secret"
    try:
        descriptor = os.open(secret_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            secret = secrets.token_urlsafe(48)
            stream.write(secret)
            return secret
    except FileExistsError:
        return secret_file.read_text(encoding="utf-8").strip()


def create_runtime_app() -> Flask:
    data_directory = Path(os.environ.get("BALLYKEEL_DATA_DIR", "/data"))
    data_directory.mkdir(parents=True, exist_ok=True)
    secure_cookies = os.environ.get("BALLYKEEL_SECURE_COOKIES", "false").lower() == "true"
    return create_app({
        "DATABASE": str(data_directory / "ballykeel.sqlite3"),
        "SECRET_KEY": _session_secret(data_directory),
        "AUTH_COOKIE_SECURE": secure_cookies,
        "SESSION_COOKIE_SECURE": secure_cookies,
        "DEBUG": False,
    })
