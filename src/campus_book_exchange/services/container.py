"""Application service composition."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from campus_book_exchange.repositories import (
    BookListingRepository,
    InMemoryBookListingRepository,
    InMemoryOfferRepository,
    InMemoryStudentRepository,
    OfferRepository,
    SQLiteBookListingRepository,
    SQLiteDatabase,
    SQLiteOfferRepository,
    SQLiteStudentRepository,
    StudentRepository,
)

from .listing_service import ListingService
from .offer_service import OfferService
from .student_access_service import StudentAccessService


@dataclass(slots=True)
class ApplicationServices:
    """Services available to routes for one application instance."""

    listing_service: ListingService
    offer_service: OfferService
    student_access_service: StudentAccessService
    offer_repository: OfferRepository


def create_services(
    clock: Callable[[], datetime] | None = None,
    *,
    database: SQLiteDatabase | None = None,
) -> ApplicationServices:
    """Create repositories and their application services."""
    if database is None:
        listing_repository: BookListingRepository = InMemoryBookListingRepository()
        offer_repository: OfferRepository = InMemoryOfferRepository(
            listing_repository
        )
        student_repository: StudentRepository = InMemoryStudentRepository()
    else:
        listing_repository = SQLiteBookListingRepository(database)
        offer_repository = SQLiteOfferRepository(database)
        student_repository = SQLiteStudentRepository(database)

    return ApplicationServices(
        listing_service=ListingService(
            listing_repository,
            clock=clock,
            offer_repository=offer_repository,
        ),
        offer_service=OfferService(
            listing_repository,
            offer_repository,
            clock=clock,
        ),
        student_access_service=StudentAccessService(student_repository),
        offer_repository=offer_repository,
    )
