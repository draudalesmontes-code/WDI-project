"""Staff login and session-protected catalogue routes."""

import sqlite3

from flask import g, redirect, render_template, request, url_for

from app.catalogue.application.import_catalogue import ImportCatalogue
from app.catalogue.application.rollback_catalogue import RollbackCatalogue
from app.customer_catalogue.routes import _csrf_ok, _csrf_token, _login_response, _require_staff, routes
from app.shared.domain.value_objects.role import Role


@routes.route("/staff/login", methods=["GET", "POST"])
def staff_login():
    return _login_response(Role.STAFF, "auth/staff_login.html")


def _upload_rows(batch_id: int):
    return g.db.execute("SELECT * FROM upload_rows WHERE batch_id = ? ORDER BY row_number", (batch_id,)).fetchall()


def _preview_context(batch, rows, **extra):
    accepted = [row for row in rows if row["accepted"]]
    effective_part_numbers = {row["part_number"] for row in accepted}
    return {
        "batch": batch,
        "rows": rows,
        "accepted_count": len(accepted),
        "effective_count": len(effective_part_numbers),
        "rejected_count": len(rows) - len(accepted),
        "warning_count": sum(1 for row in rows if row["duplicate_warning"]),
        "csrf": _csrf_token(),
        **extra,
    }


@routes.route("/staff/uploads", methods=["GET", "POST"])
@_require_staff
def uploads():
    if request.method == "GET":
        return render_template("staff/upload.html", csrf=_csrf_token())
    if not _csrf_ok():
        return render_template("staff/upload.html", error="Invalid form submission.", csrf=_csrf_token()), 400
    uploaded = request.files.get("file")
    if uploaded is None:
        return render_template("staff/upload.html", error="Choose a CSV file.", csrf=_csrf_token()), 400
    try:
        batch_id, preview, resolved = ImportCatalogue(g.db).preview_upload(
            uploaded.read(), actor_id=g.identity.user_id
        )
    except (ValueError, TypeError) as exc:
        return render_template("staff/upload.html", error=str(exc), csrf=_csrf_token()), 400
    except sqlite3.Error:
        return render_template(
            "staff/upload.html",
            error="The upload could not be saved. No catalogue changes were made.",
            csrf=_csrf_token(),
        ), 500
    return redirect(url_for("routes.upload_preview", batch_id=batch_id))


@routes.get("/staff/uploads/<int:batch_id>")
@_require_staff
def upload_preview(batch_id: int):
    batch = g.db.execute(
        "SELECT * FROM upload_batches WHERE id = ? AND created_by_user_id = ?",
        (batch_id, g.identity.user_id),
    ).fetchone()
    if batch is None:
        return "Not found", 404
    rows = _upload_rows(batch_id)
    return render_template("staff/upload_preview.html", **_preview_context(batch, rows))


@routes.post("/staff/uploads/<int:batch_id>/confirm")
@_require_staff
def confirm_upload(batch_id: int):
    if not _csrf_ok():
        return render_template("staff/upload.html", error="Invalid form submission.", csrf=_csrf_token()), 400
    try:
        snapshot_id = ImportCatalogue(g.db).confirm_upload(batch_id, actor_id=g.identity.user_id)
    except ValueError as exc:
        return render_template("staff/upload.html", error=str(exc), csrf=_csrf_token()), 409
    except sqlite3.Error:
        return render_template(
            "staff/upload.html",
            error="The import could not be confirmed. No catalogue changes were made.",
            csrf=_csrf_token(),
        ), 500
    return redirect(url_for("routes.upload_preview", batch_id=batch_id, confirmed=snapshot_id))


@routes.post("/staff/uploads/<int:batch_id>/cancel")
@_require_staff
def cancel_upload(batch_id: int):
    if not _csrf_ok():
        return render_template("staff/upload.html", error="Invalid form submission.", csrf=_csrf_token()), 400
    try:
        ImportCatalogue(g.db).cancel_upload(batch_id, actor_id=g.identity.user_id)
    except ValueError as exc:
        return render_template("staff/upload.html", error=str(exc), csrf=_csrf_token()), 409
    except sqlite3.Error:
        return render_template(
            "staff/upload.html",
            error="The preview could not be cancelled. No catalogue changes were made.",
            csrf=_csrf_token(),
        ), 500
    return redirect(url_for("routes.upload_preview", batch_id=batch_id, cancelled=1))


@routes.post("/staff/rollback")
@_require_staff
def rollback():
    if not _csrf_ok():
        return render_template("staff/upload.html", error="Invalid form submission.", csrf=_csrf_token()), 400
    try:
        snapshot_id = RollbackCatalogue(g.db).rollback_active_snapshot()
    except ValueError as exc:
        return render_template("staff/upload.html", error=str(exc), csrf=_csrf_token()), 409
    except sqlite3.Error:
        return render_template(
            "staff/upload.html",
            error="The rollback could not be completed. No catalogue changes were made.",
            csrf=_csrf_token(),
        ), 500
    return redirect(url_for("routes.uploads", rollback=snapshot_id))


__all__ = ["cancel_upload", "confirm_upload", "rollback", "upload_preview", "uploads"]
