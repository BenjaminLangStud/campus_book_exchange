"""In-memory storage for offer messages."""

from dataclasses import replace
from threading import RLock

from campus_book_exchange.models import Offer
from campus_book_exchange.models import BookStatus

from .contracts import BookListingRepository, OfferCreationStatus


class InMemoryOfferRepository:
    """Store offer messages in process memory."""

    def __init__(
        self,
        listing_repository: BookListingRepository | None = None,
    ) -> None:
        self._offers: dict[str, Offer] = {}
        self._listing_repository = listing_repository
        self._lock = RLock()

    def add(self, offer: Offer) -> None:
        """Add an offer, rejecting duplicate identifiers."""
        with self._lock:
            if offer.offer_id in self._offers:
                raise ValueError("An offer with this identifier already exists.")
            self._offers[offer.offer_id] = offer

    def create_for_available_listing(
        self,
        offer: Offer,
    ) -> OfferCreationStatus:
        """Atomically verify listing eligibility and store an offer."""
        with self._lock:
            if self._listing_repository is None:
                return OfferCreationStatus.LISTING_NOT_FOUND
            listing = self._listing_repository.get(offer.listing_id)
            if listing is None:
                return OfferCreationStatus.LISTING_NOT_FOUND
            if listing.seller_id == offer.sender_id:
                return OfferCreationStatus.SELF_SUBMISSION
            if listing.status is not BookStatus.AVAILABLE or not listing.is_listed:
                return OfferCreationStatus.UNAVAILABLE
            if offer.offer_id in self._offers:
                raise ValueError("An offer with this identifier already exists.")
            self._offers[offer.offer_id] = offer
            return OfferCreationStatus.CREATED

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
