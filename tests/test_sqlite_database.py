"""Tests for SQLite schema initialization."""

from pathlib import Path

from campus_book_exchange.repositories import SQLiteDatabase


def test_initialize_creates_packaged_schema_idempotently(tmp_path: Path) -> None:
    database = SQLiteDatabase(tmp_path / "nested" / "exchange.sqlite3")

    database.initialize()
    database.initialize()

    with database.connection() as connection:
        table_names = {
            str(row["name"])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        index_names = {
            str(row["name"])
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            )
        }
        foreign_keys_enabled = connection.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0]

    assert {"students", "book_listings", "offers"} <= table_names
    assert "offers_listing_id_idx" in index_names
    assert foreign_keys_enabled == 1
