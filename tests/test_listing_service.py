"""Tests for book listing validation and lifecycle behavior."""

from datetime import timedelta
from decimal import Decimal

import pytest

from campus_book_exchange.models import BookStatus
from campus_book_exchange.services import (
    InvalidListingError,
    ListingAlreadySoldError,
    ListingOwnershipError,
    ListingService,
)
from campus_book_exchange.repositories import InMemoryBookListingRepository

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
