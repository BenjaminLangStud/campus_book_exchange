"""In-memory storage for book listings."""

from campus_book_exchange.models import BookListing


class InMemoryBookListingRepository:
    """Store book listings in process memory."""

    def __init__(self) -> None:
        self._listings: dict[str, BookListing] = {}

    def add(self, listing: BookListing) -> None:
        """Add a listing, rejecting duplicate identifiers."""
        if listing.listing_id in self._listings:
            raise ValueError("A listing with this identifier already exists.")
        self._listings[listing.listing_id] = listing

    def update(self, listing: BookListing) -> None:
        """Replace an existing listing."""
        if listing.listing_id not in self._listings:
            raise ValueError("The listing does not exist.")
        self._listings[listing.listing_id] = listing

    def get(self, listing_id: str) -> BookListing | None:
        """Return a listing by identifier, if present."""
        return self._listings.get(listing_id)

    def list_all(self) -> tuple[BookListing, ...]:
        """Return a snapshot of all stored listings."""
        return tuple(self._listings.values())

    def remove(self, listing_id: str) -> bool:
        """Remove a listing and report whether it existed."""
        return self._listings.pop(listing_id, None) is not None
