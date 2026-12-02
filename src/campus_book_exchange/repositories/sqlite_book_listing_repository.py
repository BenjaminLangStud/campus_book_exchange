"""SQLite storage for book listings."""

import sqlite3
from decimal import Decimal

from campus_book_exchange.models import BookListing, BookStatus

from .sqlite_database import SQLiteDatabase
from .sqlite_utils import deserialize_datetime, serialize_datetime


class SQLiteBookListingRepository:
    """Store book listings in SQLite."""

    def __init__(self, database: SQLiteDatabase) -> None:
        self._database = database

    def add(self, listing: BookListing) -> None:
        """Add a listing, rejecting duplicate identifiers."""
        try:
            with self._database.connection() as connection:
                connection.execute(
                    """
                    INSERT INTO book_listings (
                        listing_id, title, author, condition, asking_price,
                        seller_id, created_at, status, sold_at, is_listed
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        listing.listing_id,
                        listing.title,
                        listing.author,
                        listing.condition,
                        str(listing.asking_price),
                        listing.seller_id,
                        serialize_datetime(listing.created_at),
                        listing.status.value,
                        (
                            serialize_datetime(listing.sold_at)
                            if listing.sold_at is not None
                            else None
                        ),
                        int(listing.is_listed),
                    ),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError(
                "The listing identifier is duplicated or its seller does not exist."
            ) from error

    def update(self, listing: BookListing) -> None:
        """Persist changes to an existing listing."""
        with self._database.connection() as connection:
            cursor = connection.execute(
                """
                UPDATE book_listings
                SET title = ?, author = ?, condition = ?, asking_price = ?,
                    seller_id = ?, created_at = ?, status = ?, sold_at = ?,
                    is_listed = ?
                WHERE listing_id = ?
                """,
                (
                    listing.title,
                    listing.author,
                    listing.condition,
                    str(listing.asking_price),
                    listing.seller_id,
                    serialize_datetime(listing.created_at),
                    listing.status.value,
                    (
                        serialize_datetime(listing.sold_at)
                        if listing.sold_at is not None
                        else None
                    ),
                    int(listing.is_listed),
                    listing.listing_id,
                ),
            )
        if cursor.rowcount == 0:
            raise ValueError("The listing does not exist.")

    def get(self, listing_id: str) -> BookListing | None:
        """Return a listing by identifier, if present."""
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM book_listings WHERE listing_id = ?",
                (listing_id,),
            ).fetchone()
        return self._listing_from_row(row) if row is not None else None

    def list_all(self) -> tuple[BookListing, ...]:
        """Return all listings in insertion order."""
        with self._database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM book_listings ORDER BY rowid"
            ).fetchall()
        return tuple(self._listing_from_row(row) for row in rows)

    def remove(self, listing_id: str) -> bool:
        """Remove a listing and its offers, reporting whether it existed."""
        with self._database.connection() as connection:
            cursor = connection.execute(
                "DELETE FROM book_listings WHERE listing_id = ?",
                (listing_id,),
            )
        return cursor.rowcount > 0

    @staticmethod
    def _listing_from_row(row: sqlite3.Row) -> BookListing:
        sold_at = row["sold_at"]
        return BookListing(
            listing_id=str(row["listing_id"]),
            title=str(row["title"]),
            author=str(row["author"]),
            condition=str(row["condition"]),
            asking_price=Decimal(str(row["asking_price"])),
            seller_id=str(row["seller_id"]),
            created_at=deserialize_datetime(str(row["created_at"])),
            status=BookStatus(str(row["status"])),
            sold_at=deserialize_datetime(str(sold_at)) if sold_at is not None else None,
            is_listed=bool(row["is_listed"]),
        )
