"""Tests for in-memory offer storage."""

from campus_book_exchange.models import Offer
from campus_book_exchange.repositories import InMemoryOfferRepository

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
