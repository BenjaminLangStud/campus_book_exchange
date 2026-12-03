"""Tests for offer validation and access rules."""

from decimal import Decimal

import pytest

from campus_book_exchange.models import BookStatus, OfferStatus
from campus_book_exchange.repositories import (
    InMemoryBookListingRepository,
    InMemoryOfferRepository,
)
from campus_book_exchange.services import (
    InvalidOfferError,
    OfferListingUnavailableError,
    OfferOwnershipError,
    OfferStatusTransitionError,
    OfferSelfSubmissionError,
    OfferService,
)
from campus_book_exchange.services.listing_service import ListingService

from tests.helpers import MutableClock


@pytest.fixture
def offer_services(
    clock: MutableClock,
) -> tuple[ListingService, OfferService, InMemoryOfferRepository]:
    listing_repository = InMemoryBookListingRepository()
    offer_repository = InMemoryOfferRepository(listing_repository)
    listing_service = ListingService(listing_repository, clock=clock)
    offer_service = OfferService(listing_repository, offer_repository, clock=clock)
    return listing_service, offer_service, offer_repository


def test_create_offer_validates_content_and_stores_optional_price(
    clock: MutableClock,
    offer_services: tuple[ListingService, OfferService, InMemoryOfferRepository],
) -> None:
    listing_service, offer_service, offer_repository = offer_services
    listing = listing_service.create_listing(
        "Book",
        "Author",
        "Good",
        "25.00",
        "seller-1",
    )

    offer = offer_service.create_offer(
        listing.listing_id,
        "buyer-1",
        "  Would you accept this?  ",
        "20.50",
    )

    assert offer.sender_id == "buyer-1"
    assert offer.listing_id == listing.listing_id
    assert offer.message_text == "Would you accept this?"
    assert offer.proposed_price == Decimal("20.50")
    assert offer.created_at == clock.current_time
    assert offer_repository.list_for_listing(listing.listing_id) == (offer,)

    no_price_offer = offer_service.create_offer(
        listing.listing_id,
        "buyer-2",
        "Is the price negotiable?",
    )
    assert no_price_offer.proposed_price is None


@pytest.mark.parametrize(
    ("message_text", "proposed_price"),
    [
        (" ", None),
        ("Would you accept this?", "0"),
        ("Would you accept this?", "-1"),
        ("Would you accept this?", "not-a-price"),
        ("Would you accept this?", "Infinity"),
    ],
)
def test_create_offer_rejects_invalid_message_or_price(
    offer_services: tuple[ListingService, OfferService, InMemoryOfferRepository],
    message_text: str,
    proposed_price: str | None,
) -> None:
    listing_service, offer_service, _ = offer_services
    listing = listing_service.create_listing(
        "Book",
        "Author",
        "Good",
        "25.00",
        "seller-1",
    )
    with pytest.raises(InvalidOfferError):
        offer_service.create_offer(
            listing.listing_id,
            "buyer-1",
            message_text,
            proposed_price,
        )


def test_create_offer_rejects_oversized_message_and_extra_decimal_places(
    offer_services: tuple[ListingService, OfferService, InMemoryOfferRepository],
) -> None:
    listing_service, offer_service, _ = offer_services
    listing = listing_service.create_listing(
        "Book",
        "Author",
        "Good",
        "25.00",
        "seller-1",
    )

    with pytest.raises(InvalidOfferError, match="2,000"):
        offer_service.create_offer(
            listing.listing_id,
            "buyer-1",
            "x" * 2001,
        )
    with pytest.raises(InvalidOfferError, match="decimal places"):
        offer_service.create_offer(
            listing.listing_id,
            "buyer-1",
            "Interested",
            "20.001",
        )


def test_offers_require_another_student_and_available_listed_book(
    offer_services: tuple[ListingService, OfferService, InMemoryOfferRepository],
) -> None:
    listing_service, offer_service, offer_repository = offer_services
    listing = listing_service.create_listing(
        "Book",
        "Author",
        "Good",
        "25.00",
        "seller-1",
    )

    with pytest.raises(OfferSelfSubmissionError):
        offer_service.create_offer(
            listing.listing_id,
            "seller-1",
            "I would like to buy my own book.",
        )

    listing_service.set_listing_visibility(listing.listing_id, "seller-1", False)
    with pytest.raises(OfferListingUnavailableError):
        offer_service.create_offer(
            listing.listing_id,
            "buyer-1",
            "Would you accept an offer?",
        )
    listing_service.set_listing_visibility(listing.listing_id, "seller-1", True)
    listing_service.mark_as_sold(listing.listing_id, "seller-1")

    with pytest.raises(OfferListingUnavailableError):
        offer_service.create_offer(
            listing.listing_id,
            "buyer-1",
            "Would you accept an offer?",
        )
    assert offer_repository.list_for_listing(listing.listing_id) == ()
    assert listing.status is BookStatus.SOLD


def test_received_offers_are_limited_to_the_sellers_listings(
    offer_services: tuple[ListingService, OfferService, InMemoryOfferRepository],
) -> None:
    listing_service, offer_service, _ = offer_services
    seller_listing = listing_service.create_listing(
        "Seller book",
        "Author",
        "Good",
        "25.00",
        "seller-1",
    )
    other_listing = listing_service.create_listing(
        "Other book",
        "Author",
        "Good",
        "25.00",
        "seller-2",
    )
    offer_service.create_offer(
        seller_listing.listing_id,
        "buyer-1",
        "For seller one",
    )
    offer_service.create_offer(
        other_listing.listing_id,
        "buyer-1",
        "For seller two",
    )

    assert len(offer_service.list_received_offers("seller-1")) == 1
    assert len(offer_service.list_received_offers("seller-2")) == 1
    assert offer_service.list_received_offers("seller-3") == ()


def test_seller_unread_count_is_cleared_after_inbox_is_opened(
    offer_services: tuple[ListingService, OfferService, InMemoryOfferRepository],
) -> None:
    listing_service, offer_service, _ = offer_services
    listing = listing_service.create_listing(
        "Book",
        "Author",
        "Good",
        "25.00",
        "seller-1",
    )
    offer_service.create_offer(
        listing.listing_id,
        "buyer-1",
        "Would you accept an offer?",
    )

    assert offer_service.unread_received_count("seller-1") == 1
    assert offer_service.unread_for_listing(listing.listing_id, "seller-1") == 1
    assert offer_service.mark_received_as_read("seller-1") == 1
    assert offer_service.unread_received_count("seller-1") == 0
    assert offer_service.unread_for_listing(listing.listing_id, "seller-1") == 0


def test_seller_accepts_offer_and_listing_becomes_sold(
    clock: MutableClock,
    offer_services: tuple[ListingService, OfferService, InMemoryOfferRepository],
) -> None:
    listing_service, offer_service, _ = offer_services
    listing = listing_service.create_listing(
        "Book",
        "Author",
        "Good",
        "25.00",
        "seller-1",
    )
    offer = offer_service.create_offer(
        listing.listing_id,
        "buyer-1",
        "I would like to buy this.",
    )

    accepted = offer_service.accept_offer(offer.offer_id, "seller-1")

    assert accepted.status is OfferStatus.ACCEPTED
    assert accepted.status_updated_at == clock.current_time
    assert listing.status is BookStatus.SOLD
    assert listing.sold_at == clock.current_time

    with pytest.raises(OfferStatusTransitionError):
        offer_service.decline_offer(offer.offer_id, "seller-1")


def test_seller_decline_and_non_owner_actions_are_enforced(
    offer_services: tuple[ListingService, OfferService, InMemoryOfferRepository],
) -> None:
    listing_service, offer_service, _ = offer_services
    listing = listing_service.create_listing(
        "Book",
        "Author",
        "Good",
        "25.00",
        "seller-1",
    )
    offer = offer_service.create_offer(
        listing.listing_id,
        "buyer-1",
        "I would like to buy this.",
    )

    with pytest.raises(OfferOwnershipError):
        offer_service.accept_offer(offer.offer_id, "another-seller")

    declined = offer_service.decline_offer(offer.offer_id, "seller-1")
    assert declined.status is OfferStatus.DECLINED
    assert listing.status is BookStatus.AVAILABLE


def test_buyer_can_list_and_withdraw_sent_offer(
    offer_services: tuple[ListingService, OfferService, InMemoryOfferRepository],
) -> None:
    listing_service, offer_service, _ = offer_services
    listing = listing_service.create_listing(
        "Book",
        "Author",
        "Good",
        "25.00",
        "seller-1",
    )
    offer = offer_service.create_offer(
        listing.listing_id,
        "buyer-1",
        "I would like to buy this.",
    )

    sent_offers = offer_service.list_sent_offers("buyer-1")
    assert sent_offers == (offer,)
    assert offer_service.list_sent_offers("buyer-2") == ()

    withdrawn = offer_service.withdraw_offer(offer.offer_id, "buyer-1")
    assert withdrawn.status is OfferStatus.WITHDRAWN
    with pytest.raises(OfferStatusTransitionError):
        offer_service.withdraw_offer(offer.offer_id, "buyer-1")
