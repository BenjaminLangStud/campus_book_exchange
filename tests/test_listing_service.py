"""Tests for book listing validation and lifecycle behavior."""

from datetime import timedelta
from decimal import Decimal

import pytest

from campus_book_exchange.models import BookStatus, Offer
from campus_book_exchange.services import (
    InvalidListingError,
    ListingAlreadySoldError,
    ListingOwnershipError,
    ListingPendingOffersError,
    ListingService,
)
from campus_book_exchange.repositories import (
    InMemoryBookListingRepository,
    InMemoryOfferRepository,
)
from campus_book_exchange.services.offer_service import OfferService

from tests.helpers import MutableClock


def test_create_listing_preserves_validated_book_details(
    clock: MutableClock,
) -> None:
    listing_service = ListingService(InMemoryBookListingRepository(), clock=clock)

    listing = listing_service.create_listing(
        "  Algorithms ",
        "Ada Author",
        "Good",
        "24.50",
        "student-1",
    )

    assert listing.title == "Algorithms"
    assert listing.author == "Ada Author"
    assert listing.condition == "Good"
    assert listing.asking_price == Decimal("24.50")
    assert listing.seller_id == "student-1"
    assert listing.status is BookStatus.AVAILABLE
    assert listing.created_at == clock.current_time


@pytest.mark.parametrize(
    ("title", "author", "condition", "asking_price"),
    [
        ("", "Author", "Good", "10.00"),
        ("Title", " ", "Good", "10.00"),
        ("Title", "Author", "", "10.00"),
        ("Title", "Author", "Good", "0"),
        ("Title", "Author", "Good", "-1.00"),
        ("Title", "Author", "Good", "not-a-price"),
        ("Title", "Author", "Good", "NaN"),
        ("Title", "Author", "Good", "Infinity"),
    ],
)
def test_create_listing_rejects_missing_fields_and_invalid_prices(
    clock: MutableClock,
    title: str,
    author: str,
    condition: str,
    asking_price: str,
) -> None:
    listing_service = ListingService(InMemoryBookListingRepository(), clock=clock)

    with pytest.raises(InvalidListingError):
        listing_service.create_listing(
            title,
            author,
            condition,
            asking_price,
            "student-1",
        )


@pytest.mark.parametrize("asking_price", ["10.001", "10.1001", "999999.991"])
def test_create_listing_rejects_prices_with_too_many_decimal_places(
    clock: MutableClock,
    asking_price: str,
) -> None:
    listing_service = ListingService(InMemoryBookListingRepository(), clock=clock)

    with pytest.raises(InvalidListingError, match="decimal places"):
        listing_service.create_listing(
            "Title",
            "Author",
            "Good",
            asking_price,
            "student-1",
        )


def test_create_listing_normalizes_two_decimal_price(
    clock: MutableClock,
) -> None:
    listing_service = ListingService(InMemoryBookListingRepository(), clock=clock)

    listing = listing_service.create_listing(
        "Title",
        "Author",
        "Good",
        "24.500",
        "student-1",
    )

    assert listing.asking_price == Decimal("24.50")


@pytest.mark.parametrize(
    ("title", "author", "condition", "asking_price", "error"),
    [
        ("T" * 161, "Author", "Good", "10.00", "Title"),
        ("Title", "A" * 121, "Good", "10.00", "Author"),
        ("Title", "Author", "C" * 81, "10.00", "Condition"),
        ("Title", "Author", "Good", "1000000.00", "Asking price"),
    ],
)
def test_create_listing_rejects_oversized_fields(
    clock: MutableClock,
    title: str,
    author: str,
    condition: str,
    asking_price: str,
    error: str,
) -> None:
    listing_service = ListingService(InMemoryBookListingRepository(), clock=clock)

    with pytest.raises(InvalidListingError, match=error):
        listing_service.create_listing(
            title,
            author,
            condition,
            asking_price,
            "student-1",
        )


def test_only_owner_can_mark_listing_sold_and_sold_time_is_immutable(
    clock: MutableClock,
) -> None:
    listing_service = ListingService(InMemoryBookListingRepository(), clock=clock)
    listing = listing_service.create_listing(
        "Book",
        "Author",
        "Good",
        Decimal("12.00"),
        "seller-1",
    )

    with pytest.raises(ListingOwnershipError):
        listing_service.mark_as_sold(listing.listing_id, "student-2")

    listing_service.mark_as_sold(listing.listing_id, "seller-1")
    sold_time = listing.sold_at
    clock.current_time += timedelta(hours=1)

    with pytest.raises(ListingAlreadySoldError):
        listing_service.mark_as_sold(listing.listing_id, "seller-1")

    assert listing.status is BookStatus.SOLD
    assert listing.sold_at == sold_time


def test_only_owner_can_unlist_and_relist_a_book(clock: MutableClock) -> None:
    listing_service = ListingService(InMemoryBookListingRepository(), clock=clock)
    listing = listing_service.create_listing(
        "Book",
        "Author",
        "Good",
        "12.00",
        "seller-1",
    )

    with pytest.raises(ListingOwnershipError):
        listing_service.set_listing_visibility(listing.listing_id, "student-2", False)

    listing_service.set_listing_visibility(listing.listing_id, "seller-1", False)
    assert listing.is_listed is False
    assert listing_service.list_listings() == ()
    assert listing_service.list_listings("seller-1") == (listing,)

    listing_service.set_listing_visibility(listing.listing_id, "seller-1", True)
    assert listing.is_listed is True
    assert listing_service.list_listings() == (listing,)


def test_browse_listings_filters_sorts_and_paginates(
    clock: MutableClock,
) -> None:
    listing_service = ListingService(InMemoryBookListingRepository(), clock=clock)
    listing_service.create_listing("Algorithms", "Ada Author", "Good", "25", "seller-1")
    listing_service.create_listing("Databases", "Grace Author", "Fair", "15", "seller-1")
    listing_service.create_listing("Algebra", "Lin Author", "Good", "20", "seller-2")

    search_page = listing_service.browse_listings(
        search="ada",
        sort="title",
    )
    assert search_page.total_count == 1
    assert search_page.listings[0].title == "Algorithms"

    condition_page = listing_service.browse_listings(condition="Good")
    assert condition_page.total_count == 2

    price_page = listing_service.browse_listings(
        minimum_price="18",
        maximum_price="22",
        sort="price_low",
    )
    assert price_page.total_count == 1
    assert price_page.listings[0].title == "Algebra"

    first_page = listing_service.browse_listings(page=1)
    assert first_page.total_count == 3
    assert len(first_page.listings) == 3
    clamped_page = listing_service.browse_listings(page=999)
    assert clamped_page.page == 1


def test_unlisted_listing_visibility_depends_on_pending_offer(
    clock: MutableClock,
) -> None:
    listing_repository = InMemoryBookListingRepository()
    offer_repository = InMemoryOfferRepository(listing_repository)
    listing_service = ListingService(
        listing_repository,
        clock=clock,
        offer_repository=offer_repository,
    )
    offer_service = OfferService(
        listing_repository,
        offer_repository,
        clock=clock,
    )
    listing = listing_service.create_listing(
        "Hidden by unlisting",
        "Author",
        "Good",
        "12.00",
        "seller-1",
    )
    offer = offer_service.create_offer(
        listing.listing_id,
        "buyer-1",
        "Interested",
    )
    listing_service.set_listing_visibility(
        listing.listing_id,
        "seller-1",
        False,
    )

    assert listing_service.get_visible_listing(
        listing.listing_id,
        "seller-1",
    ) is listing
    assert listing_service.get_visible_listing(
        listing.listing_id,
        "buyer-1",
    ) is listing
    assert listing_service.get_visible_listing(
        listing.listing_id,
        "buyer-2",
    ) is None
    assert listing_service.browse_listings(
        viewer_id="buyer-1",
    ).listings == (listing,)
    assert listing_service.browse_listings(
        viewer_id="buyer-2",
    ).listings == ()

    offer_service.decline_offer(offer.offer_id, "seller-1")
    assert listing_service.get_visible_listing(
        listing.listing_id,
        "buyer-1",
    ) is None


def test_listing_deletion_is_blocked_and_unblocked_by_pending_offers(
    clock: MutableClock,
) -> None:
    listing_repository = InMemoryBookListingRepository()
    offer_repository = InMemoryOfferRepository(listing_repository)
    listing_service = ListingService(
        listing_repository,
        clock=clock,
        offer_repository=offer_repository,
    )
    offer_service = OfferService(
        listing_repository,
        offer_repository,
        clock=clock,
    )
    listing = listing_service.create_listing(
        "Protected listing",
        "Author",
        "Good",
        "12.00",
        "seller-1",
    )
    offer = offer_service.create_offer(
        listing.listing_id,
        "buyer-1",
        "Interested",
    )

    with pytest.raises(ListingPendingOffersError, match="1 pending offer"):
        listing_service.delete_listing(listing.listing_id, "seller-1")
    assert listing_service.get_listing(listing.listing_id) is listing

    offer_service.decline_offer(offer.offer_id, "seller-1")
    listing_service.delete_listing(listing.listing_id, "seller-1")
    assert listing_service.get_listing(listing.listing_id) is None


def test_owner_can_edit_and_delete_listing(clock: MutableClock) -> None:
    offer_repository = InMemoryOfferRepository()
    listing_service = ListingService(
        InMemoryBookListingRepository(),
        clock=clock,
        offer_repository=offer_repository,
    )
    listing = listing_service.create_listing(
        "Old title",
        "Old author",
        "Good",
        "12.00",
        "seller-1",
    )

    with pytest.raises(ListingOwnershipError):
        listing_service.update_listing(
            listing.listing_id,
            "student-2",
            "New title",
            "New author",
            "Fair",
            "15.00",
        )

    updated = listing_service.update_listing(
        listing.listing_id,
        "seller-1",
        "New title",
        "New author",
        "Fair",
        "15.00",
    )
    assert updated.title == "New title"
    assert updated.asking_price == Decimal("15.00")

    with pytest.raises(ListingOwnershipError):
        listing_service.delete_listing(listing.listing_id, "student-2")

    listing_service.delete_listing(listing.listing_id, "seller-1")
    assert listing_service.get_listing(listing.listing_id) is None


def test_expiry_removes_sold_listing_at_seven_days_but_keeps_unsold(
    clock: MutableClock,
) -> None:
    listing_service = ListingService(InMemoryBookListingRepository(), clock=clock)
    sold_listing = listing_service.create_listing(
        "Sold book",
        "Author",
        "Good",
        "10",
        "seller-1",
    )
    unsold_listing = listing_service.create_listing(
        "Available book",
        "Author",
        "Fair",
        "15",
        "seller-1",
    )
    listing_service.mark_as_sold(sold_listing.listing_id, "seller-1")

    clock.current_time += timedelta(days=7) - timedelta(seconds=1)
    assert listing_service.remove_expired_sold_listings() == 0
    assert listing_service.get_listing(sold_listing.listing_id) is not None

    clock.current_time += timedelta(seconds=1)
    assert listing_service.remove_expired_sold_listings() == 1
    assert listing_service.get_listing(sold_listing.listing_id) is None
    assert listing_service.get_listing(unsold_listing.listing_id) is unsold_listing


def test_expiring_listing_removes_its_offers(
    clock: MutableClock,
) -> None:
    offer_repository = InMemoryOfferRepository()
    listing_service = ListingService(
        InMemoryBookListingRepository(),
        clock=clock,
        offer_repository=offer_repository,
    )
    listing = listing_service.create_listing(
        "Book",
        "Author",
        "Good",
        "12.00",
        "seller-1",
    )
    offer = Offer(
        offer_id="offer-1",
        listing_id=listing.listing_id,
        sender_id="buyer-1",
        message_text="Would you accept this offer?",
        proposed_price=None,
        created_at=clock.current_time,
    )
    offer_repository.add(offer)
    listing_service.mark_as_sold(listing.listing_id, "seller-1")

    clock.current_time += timedelta(days=7)
    assert listing_service.remove_expired_sold_listings() == 1
    assert offer_repository.list_for_listing(listing.listing_id) == ()
