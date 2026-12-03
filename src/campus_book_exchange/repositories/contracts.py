"""Repository interfaces used by application services."""

from enum import Enum
from datetime import datetime
from typing import Protocol

from campus_book_exchange.models import BookListing, Offer, Student


class BookListingRepository(Protocol):
    """Storage operations required by the listing service."""

    def add(self, listing: BookListing) -> None: ...

    def update(self, listing: BookListing) -> None: ...

    def get(self, listing_id: str) -> BookListing | None: ...

    def list_all(self) -> tuple[BookListing, ...]: ...

    def remove(self, listing_id: str) -> bool: ...

    def mark_sold(
        self,
        listing_id: str,
        seller_id: str,
        sold_at: datetime,
    ) -> "ListingTransitionStatus": ...

    def set_visibility(
        self,
        listing_id: str,
        seller_id: str,
        is_listed: bool,
    ) -> "ListingTransitionStatus": ...

    def remove_if_owned(
        self,
        listing_id: str,
        seller_id: str,
    ) -> "ListingTransitionStatus": ...

    def remove_expired_sold(
        self,
        expiration_time: datetime,
    ) -> tuple[str, ...]: ...


class StudentRepository(Protocol):
    """Storage operations required by the student access service."""

    def add(self, student: Student) -> None: ...

    def get_by_id(self, student_id: str) -> Student | None: ...

    def get_by_username(self, username: str) -> Student | None: ...


class OfferRepository(Protocol):
    """Storage operations required for offer messages."""

    def add(self, offer: Offer) -> None: ...

    def create_for_available_listing(
        self,
        offer: Offer,
    ) -> "OfferCreationStatus": ...

    def list_for_listing(self, listing_id: str) -> tuple[Offer, ...]: ...

    def mark_as_read(self, offer_ids: tuple[str, ...]) -> int: ...

    def remove_for_listing(self, listing_id: str) -> int: ...


class OfferCreationStatus(str, Enum):
    """Outcome of an atomic offer creation attempt."""

    CREATED = "created"
    LISTING_NOT_FOUND = "listing_not_found"
    SELF_SUBMISSION = "self_submission"
    UNAVAILABLE = "unavailable"


class ListingTransitionStatus(str, Enum):
    """Outcome of an owner-authorized listing transition."""

    UPDATED = "updated"
    NOT_FOUND = "not_found"
    NOT_OWNER = "not_owner"
    ALREADY_SOLD = "already_sold"
