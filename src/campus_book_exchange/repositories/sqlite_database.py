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
            offers_table = connection.execute(
                "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'offers'"
            ).fetchone()
            if (
                offers_table is not None
                and "withdrawn" not in str(offers_table["sql"]).lower()
            ):
                connection.execute("PRAGMA foreign_keys = OFF")
                connection.execute("ALTER TABLE offers RENAME TO offers_legacy")
                connection.execute(
                    """
                    CREATE TABLE offers (
                        offer_id TEXT PRIMARY KEY,
                        listing_id TEXT NOT NULL
                            REFERENCES book_listings (listing_id) ON DELETE CASCADE,
                        sender_id TEXT NOT NULL
                            REFERENCES students (student_id),
                        message_text TEXT NOT NULL,
                        proposed_price TEXT,
                        created_at TEXT NOT NULL,
                        is_read INTEGER NOT NULL
                            CHECK (is_read IN (0, 1)),
                        status TEXT NOT NULL DEFAULT 'pending'
                            CHECK (status IN ('pending', 'accepted', 'declined', 'withdrawn')),
                        status_updated_at TEXT
                    )
                    """
                )
                legacy_columns = {
                    str(row["name"])
                    for row in connection.execute(
                        "PRAGMA table_info(offers_legacy)"
                    ).fetchall()
                }
                status_expression = (
                    "status"
                    if "status" in legacy_columns
                    else "'pending'"
                )
                status_updated_expression = (
                    "status_updated_at"
                    if "status_updated_at" in legacy_columns
                    else "NULL"
                )
                connection.execute(
                    f"""
                    INSERT INTO offers (
                        offer_id, listing_id, sender_id, message_text,
                        proposed_price, created_at, is_read, status,
                        status_updated_at
                    )
                    SELECT
                        offer_id, listing_id, sender_id, message_text,
                        proposed_price, created_at, is_read,
                        {status_expression}, {status_updated_expression}
                    FROM offers_legacy
                    """
                )
                connection.execute("DROP TABLE offers_legacy")
                connection.execute("PRAGMA foreign_keys = ON")
                connection.execute(
                    "CREATE INDEX IF NOT EXISTS offers_listing_id_idx "
                    "ON offers (listing_id)"
                )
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
