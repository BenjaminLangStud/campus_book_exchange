"""Tests for in-memory offer storage."""

from decimal import Decimal
from datetime import datetime, timezone

from campus_book_exchange.models import BookListing, Offer
from campus_book_exchange.repositories import (
    InMemoryBookListingRepository,
    InMemoryOfferRepository,
    OfferCreationStatus,
)

from tests.helpers import MutableClock


def test_offers_are_grouped_by_listing_and_removed_with_the_listing(
    clock: MutableClock,
) -> None:
    repository = InMemoryOfferRepository()
    first_offer = Offer(
        offer_id="offer-1",
        listing_id="listing-1",
        sender_id="student-1",
        message_text="Would you accept my offer?",
        proposed_price=None,
        created_at=clock.current_time,
    )
    second_offer = Offer(
        offer_id="offer-2",
        listing_id="listing-1",
        sender_id="student-2",
        message_text="I can offer 20.",
        proposed_price=None,
        created_at=clock.current_time,
    )
    unrelated_offer = Offer(
        offer_id="offer-3",
        listing_id="listing-2",
        sender_id="student-3",
        message_text="Is this available?",
        proposed_price=None,
        created_at=clock.current_time,
    )

    for offer in (first_offer, second_offer, unrelated_offer):
        repository.add(offer)

    assert repository.list_for_listing("listing-1") == (first_offer, second_offer)
    assert repository.remove_for_listing("listing-1") == 2
    assert repository.list_for_listing("listing-1") == ()
    assert repository.list_for_listing("listing-2") == (unrelated_offer,)


def test_in_memory_offer_creation_checks_listing_atomically(
    clock: MutableClock,
) -> None:
    listing_repository = InMemoryBookListingRepository()
    repository = InMemoryOfferRepository(listing_repository)
    listing = BookListing(
        "listing-1",
        "Book",
        "Author",
        "Good",
        Decimal("25"),
        "seller-1",
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    )
    listing_repository.add(listing)
    offer = Offer(
        "offer-1",
        listing.listing_id,
        "buyer-1",
        "Interested",
        None,
        clock.current_time,
    )

    assert repository.create_for_available_listing(offer) is OfferCreationStatus.CREATED
    assert repository.list_for_listing(listing.listing_id) == (offer,)

    missing = Offer(
        "offer-2",
        "missing",
        "buyer-1",
        "Interested",
        None,
        clock.current_time,
    )
    assert (
        repository.create_for_available_listing(missing)
        is OfferCreationStatus.LISTING_NOT_FOUND
    )

    self_offer = Offer(
        "offer-3",
        listing.listing_id,
        "seller-1",
        "Interested",
        None,
        clock.current_time,
    )
    assert (
        repository.create_for_available_listing(self_offer)
        is OfferCreationStatus.SELF_SUBMISSION
    )
