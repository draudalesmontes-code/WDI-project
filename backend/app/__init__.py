"""Flask application factory for the Ballykeel catalogue demo."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from flask import Flask, g

from .db import connect, initialize
from .routes import routes


def create_app(test_config: dict | None = None) -> Flask:
    root = Path(__file__).resolve().parents[2]
    app = Flask(__name__, template_folder=str(root / "frontend" / "templates"), static_folder=str(root / "frontend" / "static"))
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("BALLYKEEL_SECRET_KEY", secrets.token_hex(32)),
        DATABASE=str(root / "ballykeel.sqlite3"),
        TESTING=False,
        SESSION_COOKIE_NAME="ballykeel_csrf",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        MAX_CONTENT_LENGTH=1_100_000,
    )
    if test_config:
        app.config.update(test_config)

    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    connection = connect(app.config["DATABASE"])
    initialize(connection)
    connection.close()

    @app.before_request
    def open_database() -> None:
        g.db = connect(app.config["DATABASE"])

    @app.teardown_appcontext
    def close_database(error: BaseException | None = None) -> None:
        db = g.pop("db", None)
        if db is not None:
            db.close()

    app.register_blueprint(routes)
    return app


__all__ = ["create_app"]
