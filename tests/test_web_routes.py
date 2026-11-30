"""Integration tests for account and book-listing routes."""

from datetime import timedelta

from flask.testing import FlaskClient

from campus_book_exchange.models import BookStatus
from campus_book_exchange.services import ApplicationServices

from tests.helpers import MutableClock


def _register_and_login(client: FlaskClient, username: str) -> None:
    registration = client.post(
        "/register",
        data={"username": username, "password": "secure-password"},
    )
    assert registration.status_code == 302
    login = client.post(
        "/login",
        data={"username": username, "password": "secure-password"},
    )
    assert login.status_code == 302


def test_registration_login_and_logout_manage_session(
    client: FlaskClient,
) -> None:
    registration = client.post(
        "/register",
        data={"username": "student", "password": "secure-password"},
    )
    assert registration.status_code == 302
    assert registration.headers["Location"].endswith("/login")

    invalid_login = client.post(
        "/login",
        data={"username": "student", "password": "incorrect"},
    )
    assert invalid_login.status_code == 401

    login = client.post(
        "/login",
        data={"username": "student", "password": "secure-password"},
    )
    assert login.status_code == 302
    with client.session_transaction() as browser_session:
        assert isinstance(browser_session.get("student_id"), str)

    logout = client.post("/logout")
    assert logout.status_code == 302
    with client.session_transaction() as browser_session:
        assert "student_id" not in browser_session


def test_listing_creation_requires_login_and_displays_book_details(
    client: FlaskClient,
) -> None:
    unauthenticated = client.post(
        "/books/new",
        data={
            "title": "Operating Systems",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "31.25",
        },
    )
    assert unauthenticated.status_code == 302
    assert unauthenticated.headers["Location"].endswith("/login")

    _register_and_login(client, "seller")
    invalid_listing = client.post(
        "/books/new",
        data={
            "title": "Operating Systems",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "0",
        },
    )
    assert invalid_listing.status_code == 400
    assert b"positive amount" in invalid_listing.data

    created = client.post(
        "/books/new",
        data={
            "title": "Operating Systems",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "31.25",
        },
    )
    assert created.status_code == 302

    page = client.get("/books")
    assert page.status_code == 200
    for book_detail in (b"Operating Systems", b"A. Writer", b"Good", b"31.25"):
        assert book_detail in page.data
    assert b"Mark as sold" in page.data


def test_only_listing_owner_can_mark_a_book_sold(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Linear Algebra",
            "author": "A. Writer",
            "condition": "Very good",
            "asking_price": "20.00",
        },
    )
    listing = services.listing_service.list_listings()[0]

    client.post("/logout")
    unauthenticated = client.post(f"/books/{listing.listing_id}/sold")
    assert unauthenticated.status_code == 302
    assert unauthenticated.headers["Location"].endswith("/login")
    assert listing.status is BookStatus.AVAILABLE

    _register_and_login(client, "another-student")
    unauthorized = client.post(f"/books/{listing.listing_id}/sold")
    assert unauthorized.status_code == 403
    assert b"Only the seller" in unauthorized.data
    assert listing.status is BookStatus.AVAILABLE

    client.post("/logout")
    client.post(
        "/login",
        data={"username": "seller", "password": "secure-password"},
    )
    sold = client.post(f"/books/{listing.listing_id}/sold")
    assert sold.status_code == 302
    assert listing.status is BookStatus.SOLD
    assert b"Sold" in client.get("/books").data


def test_expired_sold_listings_are_removed_on_next_request(
    client: FlaskClient,
    clock: MutableClock,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Sold after a week",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "10",
        },
    )
    client.post(
        "/books/new",
        data={
            "title": "Still available",
            "author": "B. Writer",
            "condition": "Fair",
            "asking_price": "15",
        },
    )
    sold_listing, unsold_listing = services.listing_service.list_listings()
    client.post(f"/books/{sold_listing.listing_id}/sold")

    clock.current_time += timedelta(days=7) - timedelta(seconds=1)
    before_expiry = client.get("/books")
    assert b"Sold after a week" in before_expiry.data
    assert b"Sold" in before_expiry.data

    clock.current_time += timedelta(seconds=1)
    assert services.listing_service.get_listing(sold_listing.listing_id) is not None
    after_expiry = client.get("/books")
    assert b"Sold after a week" not in after_expiry.data
    assert b"Still available" in after_expiry.data
    assert services.listing_service.get_listing(sold_listing.listing_id) is None
    assert services.listing_service.get_listing(unsold_listing.listing_id) is not None


def test_templates_and_static_assets_are_served(client: FlaskClient) -> None:
    assert client.get("/").status_code == 302
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200
