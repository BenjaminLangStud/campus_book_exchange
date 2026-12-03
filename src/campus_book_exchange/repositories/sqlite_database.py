"""SQLite database initialization and connection management."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.resources import files
from pathlib import Path


class SQLiteDatabase:
    """Create the application schema and provide transactional connections."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    def initialize(self) -> None:
        """Create the database schema if it does not already exist."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as connection:
            schema_sql = (
                files("campus_book_exchange.repositories")
                .joinpath("schema.sql")
                .read_text(encoding="utf-8")
            )
            connection.executescript(schema_sql)
            offer_columns = {
                str(row["name"])
                for row in connection.execute("PRAGMA table_info(offers)").fetchall()
            }
            if "status" not in offer_columns:
                connection.execute(
                    """
                    ALTER TABLE offers
                    ADD COLUMN status TEXT NOT NULL DEFAULT 'pending'
                    """
                )
            if "status_updated_at" not in offer_columns:
                connection.execute(
                    "ALTER TABLE offers ADD COLUMN status_updated_at TEXT"
                )

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a connection that commits on success and rolls back on error."""
        connection = sqlite3.connect(self._path)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA busy_timeout = 5000")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
