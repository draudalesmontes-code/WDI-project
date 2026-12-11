"""Application orchestration for one-step catalogue rollback."""

from __future__ import annotations

import sqlite3

from app.catalogue.infrastructure.catalogue_repository import CatalogueRepository


class RollbackCatalogue:
    def __init__(self, connection: sqlite3.Connection):
        self.repository = CatalogueRepository(connection)

    def rollback_active_snapshot(self) -> int:
        return self.repository.rollback_active_snapshot()


def rollback_catalogue(connection: sqlite3.Connection) -> int:
    return RollbackCatalogue(connection).rollback_active_snapshot()


__all__ = ["RollbackCatalogue", "rollback_catalogue"]
