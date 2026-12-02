"""In-memory storage for offer messages."""

from dataclasses import replace

from campus_book_exchange.models import Offer


class InMemoryOfferRepository:
    """Store offer messages in process memory."""

    def __init__(self) -> None:
        self._offers: dict[str, Offer] = {}

    def add(self, offer: Offer) -> None:
        """Add an offer, rejecting duplicate identifiers."""
        if offer.offer_id in self._offers:
            raise ValueError("An offer with this identifier already exists.")
        self._offers[offer.offer_id] = offer

    def list_for_listing(self, listing_id: str) -> tuple[Offer, ...]:
        """Return offers associated with a listing in insertion order."""
        return tuple(
            offer
            for offer in self._offers.values()
            if offer.listing_id == listing_id
        )

    def mark_as_read(self, offer_ids: tuple[str, ...]) -> int:
        """Mark the specified offers as read and return the number changed."""
        marked_count = 0
        for offer_id in offer_ids:
            offer = self._offers.get(offer_id)
            if offer is not None and not offer.is_read:
                self._offers[offer_id] = replace(offer, is_read=True)
                marked_count += 1
        return marked_count

    def remove_for_listing(self, listing_id: str) -> int:
        """Remove all offers associated with a listing and return their count."""
        offer_ids = [
            offer.offer_id
            for offer in self._offers.values()
            if offer.listing_id == listing_id
        ]
        for offer_id in offer_ids:
            del self._offers[offer_id]
        return len(offer_ids)
