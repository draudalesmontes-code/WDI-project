"""Compose the customer and staff routes for application registration."""

from app.customer_catalogue.routes import routes
from app.staff_catalogue import routes as _staff_routes  # noqa: F401

__all__ = ["routes"]
