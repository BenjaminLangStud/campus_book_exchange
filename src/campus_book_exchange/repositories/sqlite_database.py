"""SQLite database initialization and connection management."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path


class SQLiteDatabase:
    """Create the application schema and provide transactional connections."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    def initialize(self) -> None:
        """Create the database schema if it does not already exist."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS students (
                    student_id TEXT PRIMARY KEY,
                    username TEXT NOT NULL,
                    username_key TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS book_listings (
                    listing_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    author TEXT NOT NULL,
                    condition TEXT NOT NULL,
                    asking_price TEXT NOT NULL,
                    seller_id TEXT NOT NULL
                        REFERENCES students (student_id),
                    created_at TEXT NOT NULL,
                    status TEXT NOT NULL
                        CHECK (status IN ('available', 'sold')),
                    sold_at TEXT,
                    is_listed INTEGER NOT NULL
                        CHECK (is_listed IN (0, 1))
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS offers (
                    offer_id TEXT PRIMARY KEY,
                    listing_id TEXT NOT NULL
                        REFERENCES book_listings (listing_id) ON DELETE CASCADE,
                    sender_id TEXT NOT NULL
                        REFERENCES students (student_id),
                    message_text TEXT NOT NULL,
                    proposed_price TEXT,
                    created_at TEXT NOT NULL,
                    is_read INTEGER NOT NULL
                        CHECK (is_read IN (0, 1))
                )
                """
            )
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS offers_listing_id_idx
                ON offers (listing_id)
                """
            )

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Yield a connection that commits on success and rolls back on error."""
        connection = sqlite3.connect(self._path)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("PRAGMA foreign_keys = ON")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
