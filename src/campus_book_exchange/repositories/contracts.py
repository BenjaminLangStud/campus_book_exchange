"""Repository interfaces used by application services."""

from typing import Protocol

from campus_book_exchange.models import BookListing, Offer, Student


class BookListingRepository(Protocol):
    """Storage operations required by the listing service."""

    def add(self, listing: BookListing) -> None: ...

    def update(self, listing: BookListing) -> None: ...

    def get(self, listing_id: str) -> BookListing | None: ...

    def list_all(self) -> tuple[BookListing, ...]: ...

    def remove(self, listing_id: str) -> bool: ...


class StudentRepository(Protocol):
    """Storage operations required by the student access service."""

    def add(self, student: Student) -> None: ...

    def get_by_id(self, student_id: str) -> Student | None: ...

    def get_by_username(self, username: str) -> Student | None: ...


class OfferRepository(Protocol):
    """Storage operations required for offer messages."""

    def add(self, offer: Offer) -> None: ...

    def list_for_listing(self, listing_id: str) -> tuple[Offer, ...]: ...

    def mark_as_read(self, offer_ids: tuple[str, ...]) -> int: ...

    def remove_for_listing(self, listing_id: str) -> int: ...
