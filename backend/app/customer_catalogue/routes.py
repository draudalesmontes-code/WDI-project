"""Customer catalogue and shared session-boundary routes."""

from __future__ import annotations

import secrets
import sqlite3
from functools import wraps

from flask import (
    Blueprint,
    current_app,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from app.catalogue.application.search_catalogue import (
    MAX_QUERY_LENGTH,
    CatalogueUnavailable,
    InvalidCatalogueData,
    QueryTooLong,
    search_catalogue,
)
from app.identity.application.authentication import (
    SESSION_COOKIE_NAME,
    AuthenticationError,
    AuthorizationError,
    InvalidSession,
    authenticate_user,
    customer_required,
    resolve_session,
    revoke_session,
    staff_required,
)
from app.identity.domain.entities.user_identity import UserIdentity
from app.shared.domain.value_objects.role import Role

routes = Blueprint("routes", __name__)


def _identity() -> UserIdentity | None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        return None
    try:
        return resolve_session(g.db, token)
    except InvalidSession:
        return None


def _home_endpoint(identity: UserIdentity) -> str:
    return "routes.uploads" if identity.role is Role.STAFF else "routes.catalogue"


def _require_customer(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        try:
            identity = customer_required(_identity())
        except AuthorizationError:
            return redirect(url_for("routes.login", next=request.path))
        g.identity = identity
        return view(*args, **kwargs)

    return wrapped


def _require_staff(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        try:
            identity = staff_required(_identity())
        except AuthorizationError:
            return redirect(url_for("routes.staff_login", next=request.path))
        g.identity = identity
        return view(*args, **kwargs)

    return wrapped


def _csrf_token() -> str:
    session.setdefault("csrf", secrets.token_urlsafe(24))
    return session["csrf"]


def _csrf_ok() -> bool:
    expected = session.get("csrf")
    supplied = request.form.get("csrf", "")
    return bool(expected and supplied.isascii() and secrets.compare_digest(supplied, expected))


@routes.route("/login", methods=["GET", "POST"])
def login():
    return _login_response(Role.CUSTOMER, "auth/customer_login.html")


def _login_response(required_role: Role, template_name: str):
    if request.method == "POST":
        if not _csrf_ok():
            return render_template(template_name, error="Invalid form submission.", csrf=_csrf_token()), 400
        try:
            authenticated = authenticate_user(
                g.db, request.form.get("email", ""), request.form.get("password", ""),
                required_role=required_role,
                previous_token=request.cookies.get(SESSION_COOKIE_NAME),
            )
        except AuthenticationError:
            return render_template(template_name, error="Invalid email or password.", csrf=_csrf_token()), 401
        except sqlite3.Error:
            current_app.logger.exception("User session creation failed")
            return render_template(template_name, error="Login unavailable.", csrf=_csrf_token()), 503
        response = redirect(url_for(_home_endpoint(authenticated.identity)))
        response.set_cookie(
            SESSION_COOKIE_NAME, authenticated.token, httponly=True, samesite="Lax",
            secure=request.is_secure or current_app.config.get("AUTH_COOKIE_SECURE", False),
        )
        return response
    return render_template(template_name, csrf=_csrf_token())


@routes.get("/")
def index():
    identity = _identity()
    return redirect(url_for(_home_endpoint(identity) if identity else "routes.login"))


@routes.post("/logout")
def logout():
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not _csrf_ok():
        return "Invalid form submission.", 400
    try:
        identity = _identity()
        if token:
            revoke_session(g.db, token)
    except sqlite3.Error:
        current_app.logger.exception("User session revocation failed")
        return "Logout unavailable.", 503
    login_endpoint = "routes.staff_login" if identity and identity.role is Role.STAFF else "routes.login"
    response = redirect(url_for(login_endpoint))
    response.delete_cookie(SESSION_COOKIE_NAME)
    return response


@routes.get("/catalogue")
def catalogue():
    query = request.args.get("q", "").strip()
    # Resolve the session entitlement and catalogue on one SQLite read snapshot.
    with g.db:
        g.db.execute("BEGIN")
        try:
            identity = customer_required(_identity())
        except AuthorizationError:
            return redirect(url_for("routes.login", next=request.path))
        try:
            results = search_catalogue(g.db, query, identity.price_level)
            user = g.db.execute("SELECT email FROM users WHERE id = ?", (identity.user_id,)).fetchone()
        except (sqlite3.Error, CatalogueUnavailable, InvalidCatalogueData):
            current_app.logger.exception("Customer catalogue read failed")
            return render_template("catalogue/search.html", query="", results=[], error="Catalogue unavailable."), 503
        except QueryTooLong as exc:
            return render_template("catalogue/search.html", query=query[:MAX_QUERY_LENGTH], results=[], error=str(exc)), 400
    return render_template(
        "catalogue/search.html", query=query, results=results,
        current_user_name=user[0], membership_level=identity.price_level.value.title(),
    )


__all__ = [
    "_csrf_ok",
    "_csrf_token",
    "_identity",
    "_login_response",
    "_require_staff",
    "routes",
]
