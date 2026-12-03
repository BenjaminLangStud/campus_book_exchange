"""SQLite storage for offer messages."""

import sqlite3
from decimal import Decimal

from datetime import datetime

from campus_book_exchange.models import Offer, OfferStatus

from .contracts import OfferCreationStatus, OfferTransitionStatus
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
                        proposed_price, created_at, is_read, status,
                        status_updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        offer.status.value,
                        (
                            serialize_datetime(offer.status_updated_at)
                            if offer.status_updated_at is not None
                            else None
                        ),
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
                        proposed_price, created_at, is_read, status,
                        status_updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                        offer.status.value,
                        (
                            serialize_datetime(offer.status_updated_at)
                            if offer.status_updated_at is not None
                            else None
                        ),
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

    def list_sent_by(self, sender_id: str) -> tuple[Offer, ...]:
        """Return offers submitted by one student."""
        with self._database.connection() as connection:
            rows = connection.execute(
                "SELECT * FROM offers WHERE sender_id = ? ORDER BY rowid",
                (sender_id,),
            ).fetchall()
        return tuple(self._offer_from_row(row) for row in rows)

    def count_pending_for_listing(self, listing_id: str) -> int:
        """Return the number of pending offers for a listing."""
        with self._database.connection() as connection:
            row = connection.execute(
                """
                SELECT COUNT(*) AS pending_count
                FROM offers
                WHERE listing_id = ? AND status = 'pending'
                """,
                (listing_id,),
            ).fetchone()
        return int(row["pending_count"])

    def list_pending_listing_ids_for_sender(
        self,
        sender_id: str,
    ) -> tuple[str, ...]:
        """Return listing IDs with pending offers from one sender."""
        with self._database.connection() as connection:
            rows = connection.execute(
                """
                SELECT DISTINCT listing_id
                FROM offers
                WHERE sender_id = ? AND status = 'pending'
                """,
                (sender_id,),
            ).fetchall()
        return tuple(str(row["listing_id"]) for row in rows)

    def withdraw(
        self,
        offer_id: str,
        sender_id: str,
        updated_at: datetime,
    ) -> OfferTransitionStatus:
        """Withdraw a pending offer owned by the sender."""
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT sender_id, status FROM offers WHERE offer_id = ?",
                (offer_id,),
            ).fetchone()
            if row is None:
                return OfferTransitionStatus.NOT_FOUND
            if str(row["sender_id"]) != sender_id:
                return OfferTransitionStatus.NOT_OWNER
            if str(row["status"]) != OfferStatus.PENDING.value:
                return OfferTransitionStatus.INVALID_TRANSITION
            cursor = connection.execute(
                """
                UPDATE offers
                SET status = ?, status_updated_at = ?
                WHERE offer_id = ? AND sender_id = ? AND status = ?
                """,
                (
                    OfferStatus.WITHDRAWN.value,
                    serialize_datetime(updated_at),
                    offer_id,
                    sender_id,
                    OfferStatus.PENDING.value,
                ),
            )
        return (
            OfferTransitionStatus.UPDATED
            if cursor.rowcount == 1
            else OfferTransitionStatus.INVALID_TRANSITION
        )

    def get(self, offer_id: str) -> Offer | None:
        """Return an offer by identifier."""
        with self._database.connection() as connection:
            row = connection.execute(
                "SELECT * FROM offers WHERE offer_id = ?",
                (offer_id,),
            ).fetchone()
        return self._offer_from_row(row) if row is not None else None

    def set_status(
        self,
        offer_id: str,
        seller_id: str,
        status: OfferStatus,
        updated_at: datetime,
    ) -> OfferTransitionStatus:
        """Atomically transition an offer and, for acceptance, sell its listing."""
        with self._database.connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                """
                SELECT o.status, o.listing_id,
                       b.seller_id, b.status AS listing_status,
                       b.is_listed
                FROM offers o
                JOIN book_listings b ON b.listing_id = o.listing_id
                WHERE o.offer_id = ?
                """,
                (offer_id,),
            ).fetchone()
            if row is None:
                return OfferTransitionStatus.NOT_FOUND
            if str(row["seller_id"]) != seller_id:
                return OfferTransitionStatus.NOT_OWNER
            if str(row["status"]) != OfferStatus.PENDING.value:
                return OfferTransitionStatus.INVALID_TRANSITION
            if status is OfferStatus.ACCEPTED:
                if str(row["listing_status"]) != "available" or not bool(row["is_listed"]):
                    return OfferTransitionStatus.LISTING_UNAVAILABLE
                listing_update = connection.execute(
                    """
                    UPDATE book_listings
                    SET status = 'sold', sold_at = ?
                    WHERE listing_id = ? AND seller_id = ?
                      AND status = 'available' AND is_listed = 1
                    """,
                    (
                        serialize_datetime(updated_at),
                        str(row["listing_id"]),
                        seller_id,
                    ),
                )
                if listing_update.rowcount != 1:
                    return OfferTransitionStatus.LISTING_UNAVAILABLE
            elif status is not OfferStatus.DECLINED:
                return OfferTransitionStatus.INVALID_TRANSITION

            cursor = connection.execute(
                """
                UPDATE offers
                SET status = ?, status_updated_at = ?
                WHERE offer_id = ? AND status = ?
                """,
                (
                    status.value,
                    serialize_datetime(updated_at),
                    offer_id,
                    OfferStatus.PENDING.value,
                ),
            )
            if cursor.rowcount != 1:
                return OfferTransitionStatus.INVALID_TRANSITION
        return OfferTransitionStatus.UPDATED

    @staticmethod
    def _offer_from_row(row: sqlite3.Row) -> Offer:
        proposed_price = row["proposed_price"]
        status_value = (
            str(row["status"])
            if "status" in row.keys()
            else OfferStatus.PENDING.value
        )
        status_updated_at = (
            row["status_updated_at"]
            if "status_updated_at" in row.keys()
            else None
        )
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
            status=OfferStatus(status_value),
            status_updated_at=(
                deserialize_datetime(str(status_updated_at))
                if status_updated_at is not None
                else None
            ),
        )
