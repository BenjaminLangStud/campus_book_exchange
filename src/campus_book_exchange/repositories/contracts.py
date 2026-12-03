"""Repository interfaces used by application services."""

from enum import Enum
from datetime import datetime
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from campus_book_exchange.models import BookListing, Offer, OfferStatus, Student


@dataclass(frozen=True, slots=True)
class ListingQuery:
    """Browse filters, sorting, and pagination."""

    search: str = ""
    status: str = "all"
    condition: str = ""
    minimum_price: Decimal | None = None
    maximum_price: Decimal | None = None
    sort: str = "newest"
    page: int = 1
    page_size: int = 20
    viewer_id: str | None = None
    pending_offer_listing_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ListingPage:
    """One page of listings and its result count."""

    listings: tuple[BookListing, ...]
    total_count: int
    page: int
    page_size: int

    @property
    def page_count(self) -> int:
        return max(1, (self.total_count + self.page_size - 1) // self.page_size)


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

    def query_listings(self, query: ListingQuery) -> ListingPage: ...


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

    def list_sent_by(self, sender_id: str) -> tuple[Offer, ...]: ...

    def withdraw(
        self,
        offer_id: str,
        sender_id: str,
        updated_at: datetime,
    ) -> "OfferTransitionStatus": ...

    def count_pending_for_listing(self, listing_id: str) -> int: ...

    def list_pending_listing_ids_for_sender(self, sender_id: str) -> tuple[str, ...]: ...

    def get(self, offer_id: str) -> Offer | None: ...

    def set_status(
        self,
        offer_id: str,
        seller_id: str,
        status: "OfferStatus",
        updated_at: datetime,
    ) -> "OfferTransitionStatus": ...


class OfferCreationStatus(str, Enum):
    """Outcome of an atomic offer creation attempt."""

    CREATED = "created"
    LISTING_NOT_FOUND = "listing_not_found"
    SELF_SUBMISSION = "self_submission"
    UNAVAILABLE = "unavailable"


class OfferTransitionStatus(str, Enum):
    """Outcome of an owner-authorized offer state transition."""

    UPDATED = "updated"
    NOT_FOUND = "not_found"
    NOT_OWNER = "not_owner"
    INVALID_TRANSITION = "invalid_transition"
    LISTING_UNAVAILABLE = "listing_unavailable"


class ListingTransitionStatus(str, Enum):
    """Outcome of an owner-authorized listing transition."""

    UPDATED = "updated"
    NOT_FOUND = "not_found"
    NOT_OWNER = "not_owner"
    ALREADY_SOLD = "already_sold"
    HAS_PENDING_OFFERS = "has_pending_offers"
