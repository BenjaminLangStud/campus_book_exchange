"""Repository interfaces used by application services."""

from typing import Protocol

from campus_book_exchange.models import BookListing, Student


class BookListingRepository(Protocol):
    """Storage operations required by the listing service."""

    def add(self, listing: BookListing) -> None: ...

    def get(self, listing_id: str) -> BookListing | None: ...

    def list_all(self) -> tuple[BookListing, ...]: ...

    def remove(self, listing_id: str) -> bool: ...


class StudentRepository(Protocol):
    """Storage operations required by the student access service."""

    def add(self, student: Student) -> None: ...

    def get_by_id(self, student_id: str) -> Student | None: ...

    def get_by_username(self, username: str) -> Student | None: ...
