"""Business operations for student offers on book listings."""

from collections.abc import Callable
from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

from campus_book_exchange.models import BookListing, BookStatus, Offer
from campus_book_exchange.repositories import (
    BookListingRepository,
    OfferCreationStatus,
    OfferTransitionStatus,
    OfferRepository,
)
from campus_book_exchange.models import OfferStatus
from campus_book_exchange.validation import (
    InvalidMonetaryValue,
    MAX_MONEY,
    normalize_positive_money,
)

from .listing_service import ListingNotFoundError

MAX_MESSAGE_LENGTH = 2000


class InvalidOfferError(ValueError):
    """Raised when offer data is invalid."""


class OfferListingUnavailableError(ValueError):
    """Raised when a listing cannot receive offers."""


class OfferSelfSubmissionError(PermissionError):
    """Raised when a seller attempts to offer on their own listing."""


class OfferNotFoundError(LookupError):
    """Raised when an offer does not exist."""


class OfferOwnershipError(PermissionError):
    """Raised when a student attempts to manage another seller's offer."""


class OfferStatusTransitionError(ValueError):
    """Raised when an offer state transition is invalid."""


class OfferService:
    """Validate offers and enforce listing access rules."""

    def __init__(
        self,
        listing_repository: BookListingRepository,
        offer_repository: OfferRepository,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._listing_repository = listing_repository
        self._offer_repository = offer_repository
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    def get_offer_target(self, listing_id: str, sender_id: str) -> BookListing:
        """Return a listing if the student is allowed to make an offer on it."""
        listing = self._listing_repository.get(listing_id)
        if listing is None:
            raise ListingNotFoundError("The requested book listing was not found.")
        if listing.seller_id == sender_id:
            raise OfferSelfSubmissionError("You cannot make an offer on your own book.")
        if listing.status is not BookStatus.AVAILABLE or not listing.is_listed:
            raise OfferListingUnavailableError(
                "This book is not currently accepting offers."
            )
        return listing

    def create_offer(
        self,
        listing_id: str,
        sender_id: str,
        message_text: str,
        proposed_price: Decimal | str | None = None,
    ) -> Offer:
        """Validate and store an offer from a student on an eligible listing."""
        clean_sender_id = self._required_text(sender_id, "Sender")
        clean_message = self._required_text(
            message_text,
            "Message",
            MAX_MESSAGE_LENGTH,
        )
        price = self._parse_optional_price(proposed_price)
        offer = Offer(
            offer_id=str(uuid4()),
            listing_id=listing_id,
            sender_id=clean_sender_id,
            message_text=clean_message,
            proposed_price=price,
            created_at=self._now(),
        )
        status = self._offer_repository.create_for_available_listing(offer)
        if status is OfferCreationStatus.LISTING_NOT_FOUND:
            raise ListingNotFoundError("The requested book listing was not found.")
        if status is OfferCreationStatus.SELF_SUBMISSION:
            raise OfferSelfSubmissionError(
                "You cannot make an offer on your own book."
            )
        if status is OfferCreationStatus.UNAVAILABLE:
            raise OfferListingUnavailableError(
                "This book is not currently accepting offers."
            )
        if status is not OfferCreationStatus.CREATED:
            raise RuntimeError("The offer repository returned an unknown status.")
        return offer

    def accept_offer(self, offer_id: str, seller_id: str) -> Offer:
        """Accept a pending offer and mark its listing sold atomically."""
        return self._set_offer_status(
            offer_id,
            seller_id,
            OfferStatus.ACCEPTED,
        )

    def decline_offer(self, offer_id: str, seller_id: str) -> Offer:
        """Decline a pending offer."""
        return self._set_offer_status(
            offer_id,
            seller_id,
            OfferStatus.DECLINED,
        )

    def list_sent_offers(self, sender_id: str) -> tuple[Offer, ...]:
        """Return offers submitted by the authenticated student."""
        clean_sender_id = self._required_text(sender_id, "Sender")
        offers = self._offer_repository.list_sent_by(clean_sender_id)
        return tuple(sorted(offers, key=lambda offer: offer.created_at, reverse=True))

    def withdraw_offer(self, offer_id: str, sender_id: str) -> Offer:
        """Withdraw a pending offer owned by the sender."""
        clean_sender_id = self._required_text(sender_id, "Sender")
        transition = self._offer_repository.withdraw(
            offer_id,
            clean_sender_id,
            self._now(),
        )
        if transition is OfferTransitionStatus.NOT_FOUND:
            raise OfferNotFoundError("The requested offer was not found.")
        if transition is OfferTransitionStatus.NOT_OWNER:
            raise OfferOwnershipError(
                "Only the student who sent this offer can withdraw it."
            )
        if transition is OfferTransitionStatus.INVALID_TRANSITION:
            raise OfferStatusTransitionError(
                "This offer is no longer pending."
            )
        offer = self._offer_repository.get(offer_id)
        if offer is None:
            raise OfferNotFoundError("The requested offer was not found.")
        return offer

    def _set_offer_status(
        self,
        offer_id: str,
        seller_id: str,
        status: OfferStatus,
    ) -> Offer:
        clean_seller_id = self._required_text(seller_id, "Seller")
        transition = self._offer_repository.set_status(
            offer_id,
            clean_seller_id,
            status,
            self._now(),
        )
        if transition is OfferTransitionStatus.NOT_FOUND:
            raise OfferNotFoundError("The requested offer was not found.")
        if transition is OfferTransitionStatus.NOT_OWNER:
            raise OfferOwnershipError(
                "Only the listing seller can change this offer."
            )
        if transition is OfferTransitionStatus.INVALID_TRANSITION:
            raise OfferStatusTransitionError(
                "This offer is no longer pending."
            )
        if transition is OfferTransitionStatus.LISTING_UNAVAILABLE:
            raise OfferListingUnavailableError(
                "This book is no longer accepting offers."
            )
        offer = self._offer_repository.get(offer_id)
        if offer is None:
            raise OfferNotFoundError("The requested offer was not found.")
        return offer

    def list_received_offers(self, seller_id: str) -> tuple[Offer, ...]:
        """Return offers for listings owned by the requesting seller."""
        offers = self._offers_for_seller(seller_id)
        return tuple(sorted(offers, key=lambda offer: offer.created_at, reverse=True))

    def unread_received_count(self, seller_id: str) -> int:
        """Return the number of unread offers for a seller."""
        return sum(not offer.is_read for offer in self._offers_for_seller(seller_id))

    def unread_for_listing(self, listing_id: str, seller_id: str) -> int:
        """Return unread offer count for a listing owned by the seller."""
        listing = self._listing_repository.get(listing_id)
        if listing is None:
            raise ListingNotFoundError("The requested book listing was not found.")
        if listing.seller_id != seller_id:
            return 0
        return sum(
            not offer.is_read
            for offer in self._offer_repository.list_for_listing(listing_id)
        )

    def mark_received_as_read(self, seller_id: str) -> int:
        """Mark all offers for a seller's listings as read."""
        offers = self._offers_for_seller(seller_id)
        return self._offer_repository.mark_as_read(
            tuple(offer.offer_id for offer in offers if not offer.is_read)
        )

    def _offers_for_seller(self, seller_id: str) -> tuple[Offer, ...]:
        clean_seller_id = self._required_text(seller_id, "Seller")
        return tuple(
            offer
            for listing in self._listing_repository.list_all()
            if listing.seller_id == clean_seller_id
            for offer in self._offer_repository.list_for_listing(listing.listing_id)
        )

    @staticmethod
    def _required_text(
        value: str,
        field_name: str,
        max_length: int | None = None,
    ) -> str:
        if not isinstance(value, str) or not value.strip():
            raise InvalidOfferError(f"{field_name} is required.")
        clean_value = value.strip()
        if max_length is not None and len(clean_value) > max_length:
            raise InvalidOfferError(
                f"{field_name} must be {max_length:,} characters or fewer."
            )
        return clean_value

    @staticmethod
    def _parse_optional_price(value: Decimal | str | None) -> Decimal | None:
        if value is None or value == "":
            return None
        try:
            return normalize_positive_money(value, MAX_MONEY)
        except InvalidMonetaryValue as error:
            message = str(error)
            if "decimal places" in message:
                raise InvalidOfferError(
                    "Proposed price must not contain more than two decimal places."
                ) from error
            raise InvalidOfferError(
                "Proposed price must be a positive amount no greater than EUR 999999.99."
            ) from error

    def _now(self) -> datetime:
        current_time = self._clock()
        if current_time.tzinfo is None or current_time.utcoffset() is None:
            raise ValueError("The clock must return a timezone-aware datetime.")
        return current_time
