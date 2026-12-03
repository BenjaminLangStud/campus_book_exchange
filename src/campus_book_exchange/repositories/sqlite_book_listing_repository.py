"""SQLite storage for book listings."""

import sqlite3
from datetime import datetime
from decimal import Decimal

from campus_book_exchange.models import BookListing, BookStatus

from .sqlite_database import SQLiteDatabase
from .sqlite_utils import deserialize_datetime, serialize_datetime
from .contracts import ListingPage, ListingQuery, ListingTransitionStatus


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

    def mark_sold(
        self,
        listing_id: str,
        seller_id: str,
        sold_at: datetime,
    ) -> ListingTransitionStatus:
        """Atomically verify ownership and mark a listing sold."""
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT seller_id, status FROM book_listings WHERE listing_id = ?",
                (listing_id,),
            ).fetchone()
            if row is None:
                return ListingTransitionStatus.NOT_FOUND
            if str(row["seller_id"]) != seller_id:
                return ListingTransitionStatus.NOT_OWNER
            if str(row["status"]) == BookStatus.SOLD.value:
                return ListingTransitionStatus.ALREADY_SOLD
            cursor = connection.execute(
                """
                UPDATE book_listings
                SET status = ?, sold_at = ?
                WHERE listing_id = ? AND seller_id = ? AND status = ?
                """,
                (
                    BookStatus.SOLD.value,
                    serialize_datetime(sold_at),
                    listing_id,
                    seller_id,
                    BookStatus.AVAILABLE.value,
                ),
            )
        return (
            ListingTransitionStatus.UPDATED
            if cursor.rowcount == 1
            else ListingTransitionStatus.ALREADY_SOLD
        )

    def set_visibility(
        self,
        listing_id: str,
        seller_id: str,
        is_listed: bool,
    ) -> ListingTransitionStatus:
        """Atomically verify ownership and update visibility."""
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT seller_id FROM book_listings WHERE listing_id = ?",
                (listing_id,),
            ).fetchone()
            if row is None:
                return ListingTransitionStatus.NOT_FOUND
            if str(row["seller_id"]) != seller_id:
                return ListingTransitionStatus.NOT_OWNER
            cursor = connection.execute(
                """
                UPDATE book_listings
                SET is_listed = ?
                WHERE listing_id = ? AND seller_id = ?
                """,
                (int(is_listed), listing_id, seller_id),
            )
        return (
            ListingTransitionStatus.UPDATED
            if cursor.rowcount == 1
            else ListingTransitionStatus.NOT_FOUND
        )

    def remove_if_owned(
        self,
        listing_id: str,
        seller_id: str,
    ) -> ListingTransitionStatus:
        """Atomically delete a listing when requested by its owner."""
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT seller_id FROM book_listings WHERE listing_id = ?",
                (listing_id,),
            ).fetchone()
            if row is None:
                return ListingTransitionStatus.NOT_FOUND
            if str(row["seller_id"]) != seller_id:
                return ListingTransitionStatus.NOT_OWNER
            pending_row = connection.execute(
                """
                SELECT COUNT(*) AS pending_count
                FROM offers
                WHERE listing_id = ? AND status = 'pending'
                """,
                (listing_id,),
            ).fetchone()
            if int(pending_row["pending_count"]) > 0:
                return ListingTransitionStatus.HAS_PENDING_OFFERS
            cursor = connection.execute(
                "DELETE FROM book_listings WHERE listing_id = ? AND seller_id = ?",
                (listing_id, seller_id),
            )
        return (
            ListingTransitionStatus.UPDATED
            if cursor.rowcount == 1
            else ListingTransitionStatus.NOT_FOUND
        )

    def remove_expired_sold(
        self,
        expiration_time: datetime,
    ) -> tuple[str, ...]:
        """Atomically remove expired sold listings and cascade their offers."""
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            rows = connection.execute(
                """
                SELECT listing_id
                FROM book_listings
                WHERE status = ? AND sold_at IS NOT NULL AND sold_at <= ?
                """,
                (BookStatus.SOLD.value, serialize_datetime(expiration_time)),
            ).fetchall()
            expired_ids = tuple(str(row["listing_id"]) for row in rows)
            if expired_ids:
                connection.executemany(
                    "DELETE FROM book_listings WHERE listing_id = ?",
                    ((listing_id,) for listing_id in expired_ids),
                )
        return expired_ids

    def query_listings(self, query: ListingQuery) -> ListingPage:
        """Filter, sort, and paginate listings in SQLite."""
        parameters: list[object] = []
        visibility_conditions = ["is_listed = 1"]
        if query.viewer_id is not None:
            visibility_conditions.append("seller_id = ?")
            parameters.append(query.viewer_id)
        if query.pending_offer_listing_ids:
            placeholders = ",".join(
                "?" for _ in query.pending_offer_listing_ids
            )
            visibility_conditions.append(f"listing_id IN ({placeholders})")
            parameters.extend(query.pending_offer_listing_ids)
        conditions = [
            "(" + " OR ".join(visibility_conditions) + ")"
        ]
        if query.search.strip():
            conditions.append(
                "(LOWER(title) LIKE ? OR LOWER(author) LIKE ?)"
            )
            search = f"%{query.search.strip().lower()}%"
            parameters.extend((search, search))
        if query.status == "available":
            conditions.append("status = ?")
            parameters.append("available")
        elif query.status == "sold":
            conditions.append("status = ?")
            parameters.append("sold")
        if query.condition.strip():
            conditions.append("LOWER(condition) = LOWER(?)")
            parameters.append(query.condition.strip())
        if query.minimum_price is not None:
            conditions.append("CAST(asking_price AS REAL) >= ?")
            parameters.append(float(query.minimum_price))
        if query.maximum_price is not None:
            conditions.append("CAST(asking_price AS REAL) <= ?")
            parameters.append(float(query.maximum_price))

        where_clause = " AND ".join(conditions)
        with self._database.connection() as connection:
            count_row = connection.execute(
                f"SELECT COUNT(*) AS total_count FROM book_listings WHERE {where_clause}",
                parameters,
            ).fetchone()
            total_count = int(count_row["total_count"])

            order_by = "created_at DESC, listing_id ASC"
            if query.sort == "price_low":
                order_by = "CAST(asking_price AS REAL) ASC, listing_id ASC"
            elif query.sort == "price_high":
                order_by = "CAST(asking_price AS REAL) DESC, listing_id ASC"
            elif query.sort == "title":
                order_by = "LOWER(title) ASC, listing_id ASC"

            page = max(1, query.page)
            page_count = max(1, (total_count + query.page_size - 1) // query.page_size)
            page = min(page, page_count)
            offset = (page - 1) * query.page_size
            rows = connection.execute(
                f"""
                SELECT *
                FROM book_listings
                WHERE {where_clause}
                ORDER BY {order_by}
                LIMIT ? OFFSET ?
                """,
                [*parameters, query.page_size, offset],
            ).fetchall()
        listings = tuple(self._listing_from_row(row) for row in rows)
        return ListingPage(listings, total_count, page, query.page_size)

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
