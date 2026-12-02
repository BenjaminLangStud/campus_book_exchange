"""Tests for SQLite-backed application startup and lifecycle behavior."""

from datetime import timedelta
from pathlib import Path
from typing import cast

from flask import Flask

from campus_book_exchange.app import create_app
from campus_book_exchange.services import ApplicationServices
from tests.helpers import MutableClock


def _create_sqlite_app(database_path: Path, clock: MutableClock) -> Flask:
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-only-session-key",
            "DATABASE_PATH": database_path,
        },
        clock=clock,
    )


def _get_services(app: Flask) -> ApplicationServices:
    return cast(ApplicationServices, app.extensions["campus_book_exchange"])


def test_sqlite_data_survives_application_recreation(
    tmp_path: Path,
    clock: MutableClock,
) -> None:
    database_path = tmp_path / "exchange.sqlite3"
    first_services = _get_services(_create_sqlite_app(database_path, clock))
    seller = first_services.student_access_service.register("Seller", "password")
    buyer = first_services.student_access_service.register("Buyer", "password")
    listing = first_services.listing_service.create_listing(
        "Algorithms",
        "Ada Author",
        "Good",
        "25.00",
        seller.student_id,
    )
    offer = first_services.offer_service.create_offer(
        listing.listing_id,
        buyer.student_id,
        "Would you accept my offer?",
        "20.00",
    )
    first_services.listing_service.set_listing_visibility(
        listing.listing_id,
        seller.student_id,
        False,
    )

    second_services = _get_services(_create_sqlite_app(database_path, clock))

    assert second_services.student_access_service.get_student_by_id(seller.student_id) == seller
    persisted_listing = second_services.listing_service.get_listing(listing.listing_id)
    assert persisted_listing is not None
    assert persisted_listing.is_listed is False
    assert second_services.offer_service.list_received_offers(seller.student_id) == (
        offer,
    )


def test_request_cleanup_removes_expired_sqlite_listing_and_offers(
    tmp_path: Path,
    clock: MutableClock,
) -> None:
    database_path = tmp_path / "exchange.sqlite3"
    first_app = _create_sqlite_app(database_path, clock)
    first_services = _get_services(first_app)
    seller = first_services.student_access_service.register("Seller", "password")
    buyer = first_services.student_access_service.register("Buyer", "password")
    listing = first_services.listing_service.create_listing(
        "Algorithms",
        "Ada Author",
        "Good",
        "25.00",
        seller.student_id,
    )
    first_services.offer_service.create_offer(
        listing.listing_id,
        buyer.student_id,
        "Would you accept my offer?",
    )
    first_services.listing_service.mark_as_sold(listing.listing_id, seller.student_id)

    clock.current_time += timedelta(days=7)
    second_app = _create_sqlite_app(database_path, clock)
    response = second_app.test_client().get("/books")

    assert response.status_code == 200
    second_services = _get_services(second_app)
    assert second_services.listing_service.get_listing(listing.listing_id) is None
    assert second_services.offer_repository.list_for_listing(listing.listing_id) == ()
