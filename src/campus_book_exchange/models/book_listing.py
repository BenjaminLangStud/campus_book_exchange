"""Book listing domain model."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum


class BookStatus(str, Enum):
    """Lifecycle state for a book listing."""

    AVAILABLE = "available"
    SOLD = "sold"


@dataclass(slots=True)
class BookListing:
    """A book offered by a student."""

    listing_id: str
    title: str
    author: str
    condition: str
    asking_price: Decimal
    seller_id: str
    created_at: datetime
    status: BookStatus = BookStatus.AVAILABLE
    sold_at: datetime | None = None
    is_listed: bool = True
