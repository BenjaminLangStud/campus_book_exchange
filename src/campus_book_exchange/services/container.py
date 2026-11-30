"""Application service composition."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from campus_book_exchange.repositories import (
    InMemoryBookListingRepository,
    InMemoryStudentRepository,
)

from .listing_service import ListingService
from .student_access_service import StudentAccessService


@dataclass(slots=True)
class ApplicationServices:
    """Services available to routes for one application instance."""

    listing_service: ListingService
    student_access_service: StudentAccessService


def create_services(clock: Callable[[], datetime] | None = None) -> ApplicationServices:
    """Create isolated in-memory repositories and their application services."""
    listing_repository = InMemoryBookListingRepository()
    student_repository = InMemoryStudentRepository()
    return ApplicationServices(
        listing_service=ListingService(listing_repository, clock=clock),
        student_access_service=StudentAccessService(student_repository),
    )
