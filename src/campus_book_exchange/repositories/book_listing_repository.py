"""In-memory storage for book listings."""

from datetime import datetime
from threading import RLock

from campus_book_exchange.models import BookListing
from campus_book_exchange.models import BookStatus

from .contracts import ListingTransitionStatus


class InMemoryBookListingRepository:
    """Store book listings in process memory."""

    def __init__(self) -> None:
        self._listings: dict[str, BookListing] = {}
        self._lock = RLock()

    def add(self, listing: BookListing) -> None:
        """Add a listing, rejecting duplicate identifiers."""
        with self._lock:
            if listing.listing_id in self._listings:
                raise ValueError("A listing with this identifier already exists.")
            self._listings[listing.listing_id] = listing

    def update(self, listing: BookListing) -> None:
        """Replace an existing listing."""
        with self._lock:
            if listing.listing_id not in self._listings:
                raise ValueError("The listing does not exist.")
            self._listings[listing.listing_id] = listing

    def get(self, listing_id: str) -> BookListing | None:
        """Return a listing by identifier, if present."""
        with self._lock:
            return self._listings.get(listing_id)

    def list_all(self) -> tuple[BookListing, ...]:
        """Return a snapshot of all stored listings."""
        with self._lock:
            return tuple(self._listings.values())

    def remove(self, listing_id: str) -> bool:
        """Remove a listing and report whether it existed."""
        with self._lock:
            return self._listings.pop(listing_id, None) is not None

    def mark_sold(
        self,
        listing_id: str,
        seller_id: str,
        sold_at: datetime,
    ) -> ListingTransitionStatus:
        """Atomically verify ownership and mark a listing sold."""
        with self._lock:
            listing = self._listings.get(listing_id)
            if listing is None:
                return ListingTransitionStatus.NOT_FOUND
            if listing.seller_id != seller_id:
                return ListingTransitionStatus.NOT_OWNER
            if listing.status is BookStatus.SOLD:
                return ListingTransitionStatus.ALREADY_SOLD
            listing.status = BookStatus.SOLD
            listing.sold_at = sold_at
            return ListingTransitionStatus.UPDATED

    def set_visibility(
        self,
        listing_id: str,
        seller_id: str,
        is_listed: bool,
    ) -> ListingTransitionStatus:
        """Atomically verify ownership and update listing visibility."""
        with self._lock:
            listing = self._listings.get(listing_id)
            if listing is None:
                return ListingTransitionStatus.NOT_FOUND
            if listing.seller_id != seller_id:
                return ListingTransitionStatus.NOT_OWNER
            listing.is_listed = is_listed
            return ListingTransitionStatus.UPDATED

    def remove_if_owned(
        self,
        listing_id: str,
        seller_id: str,
    ) -> ListingTransitionStatus:
        """Atomically remove a listing if the requester owns it."""
        with self._lock:
            listing = self._listings.get(listing_id)
            if listing is None:
                return ListingTransitionStatus.NOT_FOUND
            if listing.seller_id != seller_id:
                return ListingTransitionStatus.NOT_OWNER
            del self._listings[listing_id]
            return ListingTransitionStatus.UPDATED

    def remove_expired_sold(
        self,
        expiration_time: datetime,
    ) -> tuple[str, ...]:
        """Remove sold listings at or before the expiry threshold."""
        with self._lock:
            expired_ids = tuple(
                listing.listing_id
                for listing in self._listings.values()
                if listing.status is BookStatus.SOLD
                and listing.sold_at is not None
                and listing.sold_at <= expiration_time
            )
            for listing_id in expired_ids:
                del self._listings[listing_id]
            return expired_ids
