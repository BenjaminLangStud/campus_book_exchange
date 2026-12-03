"""SQLite storage for offer messages."""

import sqlite3
from decimal import Decimal

from campus_book_exchange.models import Offer

from .contracts import OfferCreationStatus
from .sqlite_database import SQLiteDatabase
from .sqlite_utils import deserialize_datetime, serialize_datetime


class SQLiteOfferRepository:
    """Store offer messages in SQLite."""

    def __init__(self, database: SQLiteDatabase) -> None:
        self._database = database

    def add(self, offer: Offer) -> None:
        """Add an offer, rejecting duplicate identifiers."""
        try:
            with self._database.connection() as connection:
                connection.execute(
                    """
                    INSERT INTO offers (
                        offer_id, listing_id, sender_id, message_text,
                        proposed_price, created_at, is_read
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        offer.offer_id,
                        offer.listing_id,
                        offer.sender_id,
                        offer.message_text,
                        (
                            str(offer.proposed_price)
                            if offer.proposed_price is not None
                            else None
                        ),
                        serialize_datetime(offer.created_at),
                        int(offer.is_read),
                    ),
                )
        except sqlite3.IntegrityError as error:
            raise ValueError(
                "The offer identifier is duplicated or its listing or sender does not exist."
            ) from error

    def create_for_available_listing(
        self,
        offer: Offer,
    ) -> OfferCreationStatus:
        """Verify listing eligibility and insert an offer in one transaction."""
        try:
            with self._database.connection() as connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute(
                    """
                    SELECT seller_id, status, is_listed
                    FROM book_listings
                    WHERE listing_id = ?
                    """,
                    (offer.listing_id,),
                ).fetchone()
                if row is None:
                    return OfferCreationStatus.LISTING_NOT_FOUND
                if str(row["seller_id"]) == offer.sender_id:
                    return OfferCreationStatus.SELF_SUBMISSION
                if str(row["status"]) != "available" or not bool(row["is_listed"]):
                    return OfferCreationStatus.UNAVAILABLE
                connection.execute(
                    """
                    INSERT INTO offers (
                        offer_id, listing_id, sender_id, message_text,
                        proposed_price, created_at, is_read
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        offer.offer_id,
                        offer.listing_id,
                        offer.sender_id,
                        offer.message_text,
                        (
                            str(offer.proposed_price)
                            if offer.proposed_price is not None
                            else None
                        ),
                        serialize_datetime(offer.created_at),
                        int(offer.is_read),
                    ),
                )
                return OfferCreationStatus.CREATED
        except sqlite3.IntegrityError as error:
            raise ValueError(
                "The offer identifier is duplicated or its listing or sender does not exist."
            ) from error

    def list_for_listing(self, listing_id: str) -> tuple[Offer, ...]:
        """Return offers for a listing in insertion order."""
        with self._database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM offers WHERE listing_id = ? ORDER BY rowid",
                (listing_id,),
            ).fetchall()
        return tuple(self._offer_from_row(row) for row in rows)

    def mark_as_read(self, offer_ids: tuple[str, ...]) -> int:
        """Mark specified unread offers as read and return the number changed."""
        if not offer_ids:
            return 0
        with self._database.connection() as connection:
            cursor = connection.executemany(
                "UPDATE offers SET is_read = 1 WHERE offer_id = ? AND is_read = 0",
                ((offer_id,) for offer_id in offer_ids),
            )
        return cursor.rowcount

    def remove_for_listing(self, listing_id: str) -> int:
        """Remove offers for a listing and return the number deleted."""
        with self._database.connection() as connection:
            cursor = connection.execute(
                "DELETE FROM offers WHERE listing_id = ?",
                (listing_id,),
            )
        return cursor.rowcount

    @staticmethod
    def _offer_from_row(row: sqlite3.Row) -> Offer:
        proposed_price = row["proposed_price"]
        return Offer(
            offer_id=str(row["offer_id"]),
            listing_id=str(row["listing_id"]),
            sender_id=str(row["sender_id"]),
            message_text=str(row["message_text"]),
            proposed_price=(
                Decimal(str(proposed_price)) if proposed_price is not None else None
            ),
            created_at=deserialize_datetime(str(row["created_at"])),
            is_read=bool(row["is_read"]),
        )
