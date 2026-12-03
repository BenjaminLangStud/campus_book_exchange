"""Tests for SQLite-backed repository behavior."""

import sqlite3
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from campus_book_exchange.models import (
    BookListing,
    BookStatus,
    Offer,
    OfferStatus,
    Student,
)
from campus_book_exchange.repositories import (
    ListingTransitionStatus,
    ListingQuery,
    OfferCreationStatus,
    OfferTransitionStatus,
    SQLiteBookListingRepository,
    SQLiteDatabase,
    SQLiteOfferRepository,
    SQLiteStudentRepository,
)


def _create_repositories(
    tmp_path: Path,
) -> tuple[
    SQLiteDatabase,
    SQLiteStudentRepository,
    SQLiteBookListingRepository,
    SQLiteOfferRepository,
]:
    database = SQLiteDatabase(tmp_path / "exchange.sqlite3")
    database.initialize()
    return (
        database,
        SQLiteStudentRepository(database),
        SQLiteBookListingRepository(database),
        SQLiteOfferRepository(database),
    )


def test_repositories_round_trip_domain_values(tmp_path: Path) -> None:
    _, student_repository, listing_repository, offer_repository = (
        _create_repositories(tmp_path)
    )
    seller = Student("seller-1", "Seller", "seller-password-hash")
    buyer = Student("buyer-1", "Buyer", "buyer-password-hash")
    student_repository.add(seller)
    student_repository.add(buyer)
    created_at = datetime(2026, 12, 2, 14, 30, tzinfo=timezone(timedelta(hours=2)))
    sold_at = datetime(2026, 12, 3, 10, 15, tzinfo=timezone.utc)
    listing = BookListing(
        listing_id="listing-1",
        title="Algorithms",
        author="Ada Author",
        condition="Good",
        asking_price=Decimal("25.400"),
        seller_id=seller.student_id,
        created_at=created_at,
        status=BookStatus.SOLD,
        sold_at=sold_at,
        is_listed=False,
    )
    offer = Offer(
        offer_id="offer-1",
        listing_id=listing.listing_id,
        sender_id=buyer.student_id,
        message_text="Would you accept my offer?",
        proposed_price=Decimal("20.050"),
        created_at=created_at,
    )

    listing_repository.add(listing)
    offer_repository.add(offer)

    assert student_repository.get_by_id(seller.student_id) == seller
    assert student_repository.get_by_username("seller") == seller
    assert listing_repository.get(listing.listing_id) == listing
    assert listing_repository.list_all() == (listing,)
    assert offer_repository.list_for_listing(listing.listing_id) == (offer,)
    restored_listing = listing_repository.get(listing.listing_id)
    assert restored_listing is not None
    assert str(restored_listing.asking_price) == "25.400"
    assert restored_listing.created_at.utcoffset() == timedelta(0)
    restored_offer = offer_repository.list_for_listing(listing.listing_id)[0]
    restored_proposed_price = restored_offer.proposed_price
    assert restored_proposed_price is not None
    assert str(restored_proposed_price) == "20.050"


def test_sqlite_listing_query_filters_sorting_and_owner_visibility(
    tmp_path: Path,
) -> None:
    _, student_repository, listing_repository, _ = _create_repositories(tmp_path)
    seller = Student("seller-1", "Seller", "seller-hash")
    buyer = Student("buyer-1", "Buyer", "buyer-hash")
    student_repository.add(seller)
    student_repository.add(buyer)
    algorithms = BookListing(
        "listing-1",
        "Algorithms",
        "Ada Author",
        "Good",
        Decimal("25"),
        seller.student_id,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    hidden = BookListing(
        "listing-2",
        "Hidden book",
        "Hidden Author",
        "Fair",
        Decimal("15"),
        seller.student_id,
        datetime(2026, 12, 3, tzinfo=timezone.utc),
        is_listed=False,
    )
    listing_repository.add(algorithms)
    listing_repository.add(hidden)

    public_page = listing_repository.query_listings(
        ListingQuery(viewer_id=buyer.student_id, search="ada")
    )
    assert public_page.total_count == 1
    assert public_page.listings == (algorithms,)

    owner_page = listing_repository.query_listings(
        ListingQuery(viewer_id=seller.student_id, search="hidden")
    )
    assert owner_page.total_count == 1
    assert owner_page.listings == (hidden,)

    sorted_page = listing_repository.query_listings(
        ListingQuery(viewer_id=None, sort="price_low")
    )
    assert sorted_page.total_count == 1
    assert sorted_page.listings == (algorithms,)


def test_student_usernames_remain_case_insensitively_unique(
    tmp_path: Path,
) -> None:
    _, student_repository, _, _ = _create_repositories(tmp_path)
    student = Student("student-1", "Straße", "password-hash")
    student_repository.add(student)

    assert student_repository.get_by_username("STRASSE") == student
    with pytest.raises(ValueError, match="username already exists"):
        student_repository.add(Student("student-2", "STRASSE", "other-hash"))

    assert student_repository.get_by_id("student-2") is None
    assert student_repository.get_by_username("straße") == student


def test_sqlite_offer_acceptance_persists_status_and_sells_listing(
    tmp_path: Path,
) -> None:
    _, student_repository, listing_repository, offer_repository = (
        _create_repositories(tmp_path)
    )
    seller = Student("seller-1", "Seller", "seller-hash")
    buyer = Student("buyer-1", "Buyer", "buyer-hash")
    student_repository.add(seller)
    student_repository.add(buyer)
    listing = BookListing(
        "listing-1",
        "Algorithms",
        "Ada Author",
        "Good",
        Decimal("25"),
        seller.student_id,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    listing_repository.add(listing)
    offer = Offer(
        "offer-1",
        listing.listing_id,
        buyer.student_id,
        "Interested",
        None,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    offer_repository.add(offer)
    updated_at = datetime(2026, 12, 3, tzinfo=timezone.utc)

    assert (
        offer_repository.set_status(
            offer.offer_id,
            seller.student_id,
            OfferStatus.ACCEPTED,
            updated_at,
        )
        is OfferTransitionStatus.UPDATED
    )
    persisted_offer = offer_repository.get(offer.offer_id)
    persisted_listing = listing_repository.get(listing.listing_id)
    assert persisted_offer is not None
    assert persisted_offer.status is OfferStatus.ACCEPTED
    assert persisted_offer.status_updated_at == updated_at
    assert persisted_listing is not None
    assert persisted_listing.status is BookStatus.SOLD
    assert persisted_listing.sold_at == updated_at


def test_sqlite_offer_sent_inbox_and_withdrawal(
    tmp_path: Path,
) -> None:
    _, student_repository, listing_repository, offer_repository = (
        _create_repositories(tmp_path)
    )
    seller = Student("seller-1", "Seller", "seller-hash")
    buyer = Student("buyer-1", "Buyer", "buyer-hash")
    student_repository.add(seller)
    student_repository.add(buyer)
    listing = BookListing(
        "listing-1",
        "Algorithms",
        "Ada Author",
        "Good",
        Decimal("25"),
        seller.student_id,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    listing_repository.add(listing)
    offer = Offer(
        "offer-1",
        listing.listing_id,
        buyer.student_id,
        "Interested",
        None,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    offer_repository.add(offer)

    assert offer_repository.list_sent_by(buyer.student_id) == (offer,)
    updated_at = datetime(2026, 12, 3, tzinfo=timezone.utc)
    assert (
        offer_repository.withdraw(
            offer.offer_id,
            buyer.student_id,
            updated_at,
        )
        is OfferTransitionStatus.UPDATED
    )
    persisted = offer_repository.get(offer.offer_id)
    assert persisted is not None
    assert persisted.status is OfferStatus.WITHDRAWN
    assert persisted.status_updated_at == updated_at


def test_sqlite_unlisted_listing_visibility_and_delete_guard(
    tmp_path: Path,
) -> None:
    _, student_repository, listing_repository, offer_repository = (
        _create_repositories(tmp_path)
    )
    seller = Student("seller-1", "Seller", "seller-hash")
    buyer = Student("buyer-1", "Buyer", "buyer-hash")
    student_repository.add(seller)
    student_repository.add(buyer)
    listing = BookListing(
        "listing-1",
        "Algorithms",
        "Ada Author",
        "Good",
        Decimal("25"),
        seller.student_id,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
        is_listed=False,
    )
    listing_repository.add(listing)
    offer = Offer(
        "offer-1",
        listing.listing_id,
        buyer.student_id,
        "Interested",
        None,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    offer_repository.add(offer)

    pending_ids = offer_repository.list_pending_listing_ids_for_sender(
        buyer.student_id
    )
    pending_page = listing_repository.query_listings(
        ListingQuery(
            viewer_id=buyer.student_id,
            pending_offer_listing_ids=pending_ids,
        )
    )
    assert pending_page.listings == (listing,)

    assert (
        listing_repository.remove_if_owned(
            listing.listing_id,
            seller.student_id,
        ).value
        == "has_pending_offers"
    )
    assert listing_repository.get(listing.listing_id) is not None

    assert (
        offer_repository.withdraw(
            offer.offer_id,
            buyer.student_id,
            datetime(2026, 12, 3, tzinfo=timezone.utc),
        ).value
        == "updated"
    )
    assert (
        listing_repository.remove_if_owned(
            listing.listing_id,
            seller.student_id,
        )
        is ListingTransitionStatus.UPDATED
    )
    assert listing_repository.get(listing.listing_id) is None


def test_offer_read_state_persists_and_listing_deletion_cascades(
    tmp_path: Path,
) -> None:
    _, student_repository, listing_repository, offer_repository = (
        _create_repositories(tmp_path)
    )
    seller = Student("seller-1", "Seller", "seller-hash")
    buyer = Student("buyer-1", "Buyer", "buyer-hash")
    student_repository.add(seller)
    student_repository.add(buyer)
    listing = BookListing(
        "listing-1",
        "Algorithms",
        "Ada Author",
        "Good",
        Decimal("25"),
        seller.student_id,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    unrelated_listing = BookListing(
        "listing-2",
        "Databases",
        "Grace Author",
        "Fair",
        Decimal("15"),
        seller.student_id,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    offer = Offer(
        "offer-1",
        listing.listing_id,
        buyer.student_id,
        "Interested",
        None,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    unrelated_offer = Offer(
        "offer-2",
        unrelated_listing.listing_id,
        buyer.student_id,
        "Is this still available?",
        None,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    listing_repository.add(listing)
    listing_repository.add(unrelated_listing)
    offer_repository.add(offer)
    offer_repository.add(unrelated_offer)

    assert offer_repository.mark_as_read((offer.offer_id, "missing")) == 1
    assert offer_repository.list_for_listing(listing.listing_id)[0].is_read is True
    assert offer_repository.mark_as_read((offer.offer_id,)) == 0
    assert listing_repository.remove(listing.listing_id) is True

    assert offer_repository.list_for_listing(listing.listing_id) == ()
    assert offer_repository.list_for_listing(unrelated_listing.listing_id) == (
        unrelated_offer,
    )


def test_sqlite_offer_creation_checks_listing_in_one_transaction(
    tmp_path: Path,
) -> None:
    _, student_repository, listing_repository, offer_repository = (
        _create_repositories(tmp_path)
    )
    seller = Student("seller-1", "Seller", "seller-hash")
    buyer = Student("buyer-1", "Buyer", "buyer-hash")
    student_repository.add(seller)
    student_repository.add(buyer)
    listing = BookListing(
        "listing-1",
        "Algorithms",
        "Ada Author",
        "Good",
        Decimal("25"),
        seller.student_id,
        datetime(2026, 12, 2, tzinfo=timezone.utc),
    )
    listing_repository.add(listing)
    created_at = datetime(2026, 12, 2, tzinfo=timezone.utc)

    offer = Offer(
        "offer-1",
        listing.listing_id,
        buyer.student_id,
        "Interested",
        None,
        created_at,
    )
    assert (
        offer_repository.create_for_available_listing(offer)
        is OfferCreationStatus.CREATED
    )
    assert offer_repository.list_for_listing(listing.listing_id) == (offer,)

    missing_offer = Offer(
        "offer-2",
        "missing",
        buyer.student_id,
        "Interested",
        None,
        created_at,
    )
    assert (
        offer_repository.create_for_available_listing(missing_offer)
        is OfferCreationStatus.LISTING_NOT_FOUND
    )

    self_offer = Offer(
        "offer-3",
        listing.listing_id,
        seller.student_id,
        "Interested",
        None,
        created_at,
    )
    assert (
        offer_repository.create_for_available_listing(self_offer)
        is OfferCreationStatus.SELF_SUBMISSION
    )

    listing.status = BookStatus.SOLD
    listing_repository.update(listing)
    sold_offer = Offer(
        "offer-4",
        listing.listing_id,
        buyer.student_id,
        "Interested",
        None,
        created_at,
    )
    assert (
        offer_repository.create_for_available_listing(sold_offer)
        is OfferCreationStatus.UNAVAILABLE
    )


def test_failed_transaction_rolls_back_earlier_writes_without_losing_committed_data(
    tmp_path: Path,
) -> None:
    database, student_repository, _, _ = _create_repositories(tmp_path)
    existing_student = Student("student-1", "Existing", "existing-hash")
    student_repository.add(existing_student)

    with pytest.raises(ValueError, match="username already exists"):
        student_repository.add(Student("student-2", "EXISTING", "duplicate-hash"))
    assert student_repository.get_by_id("student-2") is None

    with pytest.raises(sqlite3.IntegrityError):
        with database.connection() as connection:
            connection.execute(
                """
                INSERT INTO students (student_id, username, username_key, password_hash)
                VALUES (?, ?, ?, ?)
                """,
                ("student-3", "Temporary", "temporary", "temporary-hash"),
            )
            connection.execute(
                """
                INSERT INTO students (student_id, username, username_key, password_hash)
                VALUES (?, ?, ?, ?)
                """,
                ("student-4", "Duplicate", "existing", "duplicate-hash"),
            )

    assert student_repository.get_by_id("student-3") is None
    assert student_repository.get_by_id(existing_student.student_id) == existing_student
