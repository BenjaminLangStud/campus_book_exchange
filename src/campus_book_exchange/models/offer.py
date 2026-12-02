"""Offer message domain model."""

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal


@dataclass(frozen=True, slots=True)
class Offer:
    """A message from a student about a book listing."""

    offer_id: str
    listing_id: str
    sender_id: str
    message_text: str
    proposed_price: Decimal | None
    created_at: datetime
    is_read: bool = False
