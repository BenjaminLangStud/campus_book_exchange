"""In-memory data repositories."""

from .book_listing_repository import InMemoryBookListingRepository
from .contracts import BookListingRepository, StudentRepository
from .student_repository import InMemoryStudentRepository

__all__ = [
    "BookListingRepository",
    "InMemoryBookListingRepository",
    "InMemoryStudentRepository",
    "StudentRepository",
]
