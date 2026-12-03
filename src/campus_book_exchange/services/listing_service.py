"""Business operations for creating and managing book listings."""

from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from campus_book_exchange.models import BookListing, BookStatus
from campus_book_exchange.repositories import BookListingRepository, OfferRepository

MAX_TITLE_LENGTH = 160
MAX_AUTHOR_LENGTH = 120
MAX_CONDITION_LENGTH = 80
MAX_ASKING_PRICE = Decimal("999999.99")


class InvalidListingError(ValueError):
    """Raised when listing data is invalid."""


class ListingNotFoundError(LookupError):
    """Raised when a requested listing does not exist."""


class ListingOwnershipError(PermissionError):
    """Raised when a student attempts to change another student's listing."""


class ListingAlreadySoldError(ValueError):
    """Raised when a sold listing is marked sold again."""


class ListingService:
    """Validate and manage the book listing lifecycle."""

    def __init__(
        self,
        repository: BookListingRepository,
        clock: Callable[[], datetime] | None = None,
        sold_listing_lifetime: timedelta = timedelta(days=7),
        offer_repository: OfferRepository | None = None,
    ) -> None:
        if sold_listing_lifetime <= timedelta(0):
            raise ValueError("Sold listing lifetime must be positive.")
        self._repository = repository
        self._offer_repository = offer_repository
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._sold_listing_lifetime = sold_listing_lifetime

    def create_listing(
        self,
        title: str,
        author: str,
        condition: str,
        asking_price: Decimal | str,
        seller_id: str,
    ) -> BookListing:
        """Validate and store a new listing for its seller."""
        clean_title = self._required_text(title, "Title", MAX_TITLE_LENGTH)
        clean_author = self._required_text(author, "Author", MAX_AUTHOR_LENGTH)
        clean_condition = self._required_text(
            condition,
            "Condition",
            MAX_CONDITION_LENGTH,
        )
        clean_seller_id = self._required_text(seller_id, "Seller")
        price = self._parse_price(asking_price)

        listing = BookListing(
            listing_id=str(uuid4()),
            title=clean_title,
            author=clean_author,
            condition=clean_condition,
            asking_price=price,
            seller_id=clean_seller_id,
            created_at=self._now(),
        )
        self._repository.add(listing)
        return listing

    def get_listing(self, listing_id: str) -> BookListing | None:
        """Return one listing by identifier, if present."""
        return self._repository.get(listing_id)

    def list_listings(self, viewer_id: str | None = None) -> tuple[BookListing, ...]:
        """Return public listings and any unlisted listings owned by the viewer."""
        return tuple(
            listing
            for listing in self._repository.list_all()
            if listing.is_listed or listing.seller_id == viewer_id
        )

    def set_listing_visibility(
        self,
        listing_id: str,
        seller_id: str,
        is_listed: bool,
    ) -> BookListing:
        """List or unlist a book when requested by its owner."""
        listing = self._repository.get(listing_id)
        if listing is None:
            raise ListingNotFoundError("The requested book listing was not found.")
        if listing.seller_id != seller_id:
            raise ListingOwnershipError(
                "Only the seller can change this listing's visibility."
            )

        listing.is_listed = is_listed
        self._repository.update(listing)
        return listing

    def mark_as_sold(self, listing_id: str, seller_id: str) -> BookListing:
        """Mark a listing sold if the requesting student owns it."""
        listing = self._repository.get(listing_id)
        if listing is None:
            raise ListingNotFoundError("The requested book listing was not found.")
        if listing.seller_id != seller_id:
            raise ListingOwnershipError("Only the seller can mark this book as sold.")
        if listing.status is BookStatus.SOLD:
            raise ListingAlreadySoldError("This book listing is already sold.")

        listing.status = BookStatus.SOLD
        listing.sold_at = self._now()
        self._repository.update(listing)
        return listing

    def remove_expired_sold_listings(self) -> int:
        """Remove sold listings whose seven-day retention period has elapsed."""
        expiration_time = self._now() - self._sold_listing_lifetime
        expired_ids = [
            listing.listing_id
            for listing in self._repository.list_all()
            if listing.status is BookStatus.SOLD
            and listing.sold_at is not None
            and listing.sold_at <= expiration_time
        ]
        for listing_id in expired_ids:
            removed = self._repository.remove(listing_id)
            if removed and self._offer_repository is not None:
                self._offer_repository.remove_for_listing(listing_id)
        return len(expired_ids)

    @staticmethod
    def _required_text(
        value: str,
        field_name: str,
        max_length: int | None = None,
    ) -> str:
        if not isinstance(value, str) or not value.strip():
            raise InvalidListingError(f"{field_name} is required.")
        clean_value = value.strip()
        if max_length is not None and len(clean_value) > max_length:
            raise InvalidListingError(
                f"{field_name} must be {max_length} characters or fewer."
            )
        return clean_value

    @staticmethod
    def _parse_price(value: Decimal | str) -> Decimal:
        if not isinstance(value, (Decimal, str)):
            raise InvalidListingError("Asking price must be a valid positive amount.")
        try:
            price = value if isinstance(value, Decimal) else Decimal(value)
        except (InvalidOperation, TypeError, ValueError) as error:
            raise InvalidListingError("Asking price must be a valid positive amount.") from error
        if (
            not price.is_finite()
            or price <= Decimal("0")
            or price > MAX_ASKING_PRICE
        ):
            raise InvalidListingError(
                "Asking price must be a positive amount no greater than €999,999.99."
            )
        return price

    def _now(self) -> datetime:
        current_time = self._clock()
        if current_time.tzinfo is None or current_time.utcoffset() is None:
            raise ValueError("The clock must return a timezone-aware datetime.")
        return current_time
