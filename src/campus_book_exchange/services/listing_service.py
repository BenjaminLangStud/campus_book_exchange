"""Business operations for creating and managing book listings."""

from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

from campus_book_exchange.models import BookListing, BookStatus
from campus_book_exchange.repositories import (
    BookListingRepository,
    ListingTransitionStatus,
    OfferRepository,
    ListingPage,
    ListingQuery,
)
from campus_book_exchange.validation import (
    InvalidMonetaryValue,
    MAX_MONEY,
    normalize_positive_money,
)

MAX_TITLE_LENGTH = 160
MAX_AUTHOR_LENGTH = 120
MAX_CONDITION_LENGTH = 80
MAX_ASKING_PRICE = MAX_MONEY


class InvalidListingError(ValueError):
    """Raised when listing data is invalid."""


class ListingNotFoundError(LookupError):
    """Raised when a requested listing does not exist."""


class ListingOwnershipError(PermissionError):
    """Raised when a student attempts to change another student's listing."""


class ListingAlreadySoldError(ValueError):
    """Raised when a sold listing is marked sold again."""


class InvalidListingQueryError(ValueError):
    """Raised when browse filters or pagination are invalid."""


class ListingPendingOffersError(ValueError):
    """Raised when a listing cannot be deleted while pending offers remain."""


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
        pending_ids = (
            self._offer_repository.list_pending_listing_ids_for_sender(viewer_id)
            if self._offer_repository is not None and viewer_id is not None
            else ()
        )
        return tuple(
            listing
            for listing in self._repository.list_all()
            if listing.is_listed
            or listing.seller_id == viewer_id
            or listing.listing_id in pending_ids
        )

    def get_visible_listing(
        self,
        listing_id: str,
        viewer_id: str | None,
    ) -> BookListing | None:
        """Return a listing visible to a public viewer or pending-offer sender."""
        listing = self._repository.get(listing_id)
        if listing is None:
            return None
        if listing.is_listed or listing.seller_id == viewer_id:
            return listing
        if viewer_id is not None and self._offer_repository is not None:
            pending_ids = (
                self._offer_repository.list_pending_listing_ids_for_sender(viewer_id)
            )
            if listing.listing_id in pending_ids:
                return listing
        return None

    def browse_listings(
        self,
        *,
        viewer_id: str | None = None,
        search: str = "",
        status: str = "all",
        condition: str = "",
        minimum_price: Decimal | str | None = None,
        maximum_price: Decimal | str | None = None,
        sort: str = "newest",
        page: int = 1,
    ) -> ListingPage:
        """Validate browse parameters and return a paginated listing page."""
        if status not in {"all", "available", "sold"}:
            raise InvalidListingQueryError("Status filter is invalid.")
        if sort not in {"newest", "price_low", "price_high", "title"}:
            raise InvalidListingQueryError("Sort option is invalid.")
        if not isinstance(page, int) or isinstance(page, bool) or page < 1:
            raise InvalidListingQueryError("Page must be a positive number.")
        if len(search) > 160:
            raise InvalidListingQueryError("Search text is too long.")
        if len(condition) > MAX_CONDITION_LENGTH:
            raise InvalidListingQueryError("Condition filter is too long.")

        minimum = self._parse_optional_query_price(minimum_price)
        maximum = self._parse_optional_query_price(maximum_price)
        if (
            minimum is not None
            and maximum is not None
            and minimum > maximum
        ):
            raise InvalidListingQueryError(
                "Minimum price cannot exceed maximum price."
            )
        query = ListingQuery(
            search=search.strip(),
            status=status,
            condition=condition.strip(),
            minimum_price=minimum,
            maximum_price=maximum,
            sort=sort,
            page=page,
            page_size=20,
            viewer_id=viewer_id,
            pending_offer_listing_ids=(
                self._offer_repository.list_pending_listing_ids_for_sender(viewer_id)
                if self._offer_repository is not None and viewer_id is not None
                else ()
            ),
        )
        return self._repository.query_listings(query)

    def set_listing_visibility(
        self,
        listing_id: str,
        seller_id: str,
        is_listed: bool,
    ) -> BookListing:
        """List or unlist a book when requested by its owner."""
        status = self._repository.set_visibility(
            listing_id,
            seller_id,
            is_listed,
        )
        if status is ListingTransitionStatus.NOT_FOUND:
            raise ListingNotFoundError("The requested book listing was not found.")
        if status is ListingTransitionStatus.NOT_OWNER:
            raise ListingOwnershipError(
                "Only the seller can change this listing's visibility."
            )
        listing = self._repository.get(listing_id)
        if listing is None:
            raise ListingNotFoundError("The requested book listing was not found.")
        return listing

    def mark_as_sold(self, listing_id: str, seller_id: str) -> BookListing:
        """Mark a listing sold if the requesting student owns it."""
        status = self._repository.mark_sold(
            listing_id,
            seller_id,
            self._now(),
        )
        if status is ListingTransitionStatus.NOT_FOUND:
            raise ListingNotFoundError("The requested book listing was not found.")
        if status is ListingTransitionStatus.NOT_OWNER:
            raise ListingOwnershipError("Only the seller can mark this book as sold.")
        if status is ListingTransitionStatus.ALREADY_SOLD:
            raise ListingAlreadySoldError("This book listing is already sold.")
        listing = self._repository.get(listing_id)
        if listing is None:
            raise ListingNotFoundError("The requested book listing was not found.")
        return listing

    def remove_expired_sold_listings(self) -> int:
        """Remove sold listings whose seven-day retention period has elapsed."""
        expiration_time = self._now() - self._sold_listing_lifetime
        expired_ids = self._repository.remove_expired_sold(expiration_time)
        for listing_id in expired_ids:
            if self._offer_repository is not None:
                self._offer_repository.remove_for_listing(listing_id)
        return len(expired_ids)

    def update_listing(
        self,
        listing_id: str,
        seller_id: str,
        title: str,
        author: str,
        condition: str,
        asking_price: Decimal | str,
    ) -> BookListing:
        """Validate and update editable fields for a listing owner."""
        listing = self._repository.get(listing_id)
        if listing is None:
            raise ListingNotFoundError("The requested book listing was not found.")
        if listing.seller_id != seller_id:
            raise ListingOwnershipError("Only the seller can edit this book.")

        clean_title = self._required_text(title, "Title", MAX_TITLE_LENGTH)
        clean_author = self._required_text(author, "Author", MAX_AUTHOR_LENGTH)
        clean_condition = self._required_text(
            condition,
            "Condition",
            MAX_CONDITION_LENGTH,
        )
        price = self._parse_price(asking_price)
        listing.title = clean_title
        listing.author = clean_author
        listing.condition = clean_condition
        listing.asking_price = price
        self._repository.update(listing)
        return listing

    def delete_listing(
        self,
        listing_id: str,
        seller_id: str,
    ) -> None:
        """Permanently remove a listing owned by the requester."""
        pending_count = self.pending_offer_count(listing_id)
        if pending_count > 0:
            raise ListingPendingOffersError(
                f"This listing has {pending_count} pending "
                f"{'offer' if pending_count == 1 else 'offers'}."
            )
        status = self._repository.remove_if_owned(listing_id, seller_id)
        if status is ListingTransitionStatus.NOT_FOUND:
            raise ListingNotFoundError("The requested book listing was not found.")
        if status is ListingTransitionStatus.NOT_OWNER:
            raise ListingOwnershipError("Only the seller can delete this book.")
        if status is ListingTransitionStatus.HAS_PENDING_OFFERS:
            pending_count = self.pending_offer_count(listing_id)
            raise ListingPendingOffersError(
                f"This listing has {pending_count} pending "
                f"{'offer' if pending_count == 1 else 'offers'}."
            )
        if self._offer_repository is not None:
            self._offer_repository.remove_for_listing(listing_id)

    def pending_offer_count(self, listing_id: str) -> int:
        """Return pending offer count used to protect listing deletion."""
        if self._offer_repository is None:
            return 0
        return self._offer_repository.count_pending_for_listing(listing_id)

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
        try:
            return normalize_positive_money(value, MAX_ASKING_PRICE)
        except InvalidMonetaryValue as error:
            message = str(error)
            if "decimal places" in message:
                raise InvalidListingError(
                    "Asking price must not contain more than two decimal places."
                ) from error
            raise InvalidListingError(
                "Asking price must be a positive amount no greater than EUR 999999.99."
            ) from error

    @staticmethod
    def _parse_optional_query_price(
        value: Decimal | str | None,
    ) -> Decimal | None:
        if value is None or value == "":
            return None
        try:
            return normalize_positive_money(value, MAX_ASKING_PRICE)
        except InvalidMonetaryValue as error:
            raise InvalidListingQueryError(
                "Price filters must be positive amounts no greater than EUR 999999.99."
            ) from error

    def _now(self) -> datetime:
        current_time = self._clock()
        if current_time.tzinfo is None or current_time.utcoffset() is None:
            raise ValueError("The clock must return a timezone-aware datetime.")
        return current_time
