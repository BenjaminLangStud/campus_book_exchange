"""Integration tests for account and book-listing routes."""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from flask import Flask
from flask.testing import FlaskClient

from campus_book_exchange.app import create_app
from campus_book_exchange.models import BookStatus, Offer, OfferStatus
from campus_book_exchange.services import ApplicationServices
from campus_book_exchange.services.listing_service import (
    MAX_AUTHOR_LENGTH,
    MAX_CONDITION_LENGTH,
    MAX_TITLE_LENGTH,
)
from campus_book_exchange.services.offer_service import MAX_MESSAGE_LENGTH
from campus_book_exchange.services.student_access_service import (
    MAX_PASSWORD_LENGTH,
    MAX_USERNAME_LENGTH,
    MIN_PASSWORD_LENGTH,
    MIN_USERNAME_LENGTH,
)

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


def _login(client: FlaskClient, username: str) -> None:
    response = client.post(
        "/login",
        data={"username": username, "password": "secure-password"},
    )
    assert response.status_code == 302


def test_routes_are_registered_on_feature_blueprints(app: Flask) -> None:
    assert set(app.blueprints) == {"auth", "books", "offers"}

    route_endpoints = {
        rule.rule: rule.endpoint
        for rule in app.url_map.iter_rules()
    }
    assert route_endpoints["/account"] == "auth.account"
    assert route_endpoints["/books"] == "books.list_books"
    assert route_endpoints["/books/<listing_id>/offer"] == "offers.make_offer"
    assert route_endpoints["/offers"] == "offers.received_offers"


def test_registration_login_and_logout_manage_session(
    client: FlaskClient,
) -> None:
    registration = client.post(
        "/register",
        data={"username": "student", "password": "secure-password"},
    )
    assert registration.status_code == 302
    assert "tab=login" in registration.headers["Location"]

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


def test_registration_accepts_two_letter_username(
    client: FlaskClient,
) -> None:
    registration = client.post(
        "/register",
        data={"username": "AB", "password": "secret"},
    )
    assert registration.status_code == 302

    login = client.post(
        "/login",
        data={"username": "ab", "password": "secret"},
    )
    assert login.status_code == 302


def test_forms_render_backend_text_length_constraints(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    login_page = client.get("/account", query_string={"tab": "login"})
    assert f'minlength="{MIN_USERNAME_LENGTH}"'.encode() in login_page.data
    assert f'maxlength="{MAX_USERNAME_LENGTH}"'.encode() in login_page.data
    assert f'minlength="{MIN_PASSWORD_LENGTH}"'.encode() in login_page.data
    assert f'maxlength="{MAX_PASSWORD_LENGTH}"'.encode() in login_page.data

    registration_page = client.get("/account", query_string={"tab": "register"})
    assert f'minlength="{MIN_USERNAME_LENGTH}"'.encode() in registration_page.data
    assert f'maxlength="{MAX_USERNAME_LENGTH}"'.encode() in registration_page.data
    assert f'minlength="{MIN_PASSWORD_LENGTH}"'.encode() in registration_page.data
    assert f'maxlength="{MAX_PASSWORD_LENGTH}"'.encode() in registration_page.data

    _register_and_login(client, "seller")
    new_book_page = client.get("/books/new")
    assert f'maxlength="{MAX_TITLE_LENGTH}"'.encode() in new_book_page.data
    assert f'maxlength="{MAX_AUTHOR_LENGTH}"'.encode() in new_book_page.data
    assert f'maxlength="{MAX_CONDITION_LENGTH}"'.encode() in new_book_page.data
    client.post(
        "/books/new",
        data={
            "title": "Constraint test book",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "10",
        },
    )
    listing = services.listing_service.list_listings()[0]

    client.post("/logout")
    _register_and_login(client, "buyer")
    offer_page = client.get(f"/books/{listing.listing_id}/offer")
    assert f'maxlength="{MAX_MESSAGE_LENGTH}"'.encode() in offer_page.data


def test_signed_out_navigation_prioritizes_account_and_forms_autofocus(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    login_page = client.get("/account", query_string={"tab": "login"})
    assert b'class="nav-account"' in login_page.data
    assert b"Log in" in login_page.data
    assert b"Register" in login_page.data
    assert b'id="login-username" name="username"' in login_page.data
    assert b'autofocus' in login_page.data

    registration_page = client.get("/account", query_string={"tab": "register"})
    assert b'autofocus' in registration_page.data

    _register_and_login(client, "seller")
    new_book_page = client.get("/books/new")
    assert b'id="title"' in new_book_page.data
    assert b'autofocus' in new_book_page.data
    client.post(
        "/books/new",
        data={
            "title": "Human Computer Interaction",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "20",
        },
    )
    client.post("/logout")

    _register_and_login(client, "buyer")
    listing = client.get("/books")
    assert b"Human Computer Interaction" in listing.data
    listing_id = services.listing_service.list_listings()[0].listing_id
    offer_page = client.get(f"/books/{listing_id}/offer")
    assert b'id="message_text"' in offer_page.data
    assert b'autofocus' in offer_page.data


def test_login_returns_to_safe_next_target_and_rejects_external_targets(
    client: FlaskClient,
) -> None:
    registration = client.post(
        "/register",
        data={"username": "student", "password": "secure-password"},
    )
    assert registration.status_code == 302

    next_target = "/books/example-listing/offer"
    login = client.post(
        "/login",
        query_string={"next": next_target},
        data={"username": "student", "password": "secure-password"},
    )
    assert login.status_code == 302
    assert login.headers["Location"].endswith(next_target)

    client.post("/logout")
    unsafe_login = client.post(
        "/login",
        query_string={"next": "https://example.invalid/"},
        data={"username": "student", "password": "secure-password"},
    )
    assert unsafe_login.status_code == 302
    assert unsafe_login.headers["Location"].endswith("/books")


def test_account_and_offers_tabs_have_compatibility_routes(
    client: FlaskClient,
) -> None:
    account_page = client.get("/account")
    assert account_page.status_code == 200
    assert b"role=\"tab\"" in account_page.data
    assert b"aria-selected=\"true\"" in account_page.data
    assert b'id="login-username"' in account_page.data

    register_tab = client.get("/account", query_string={"tab": "register"})
    assert register_tab.status_code == 200
    assert b'id="register-username"' in register_tab.data

    login_redirect = client.get("/login")
    assert login_redirect.status_code == 302
    assert login_redirect.headers["Location"].endswith("/account?tab=login")
    register_redirect = client.get("/register")
    assert register_redirect.status_code == 302
    assert "tab=register" in register_redirect.headers["Location"]

    sent_redirect = client.get("/offers/sent")
    assert sent_redirect.status_code == 302
    assert "tab=sent" in sent_redirect.headers["Location"]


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
    for book_detail in (
        b"Operating Systems",
        b"A. Writer",
        b"Good",
        "31.25 €".encode(),
    ):
        assert book_detail in page.data
    assert b"<title>Book listings | Campus Book Exchange</title>" in page.data
    assert b"Mark as sold" in page.data

    client.post("/logout")
    signed_out_page = client.get("/books")
    assert b'<p class="offer-login-prompt">' in signed_out_page.data
    assert b"Log in to make an offer</a>" in signed_out_page.data
    assert b"next=" in signed_out_page.data
    assert b"/offer" in signed_out_page.data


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
    persisted_listing = services.listing_service.get_listing(listing.listing_id)
    assert persisted_listing is not None
    assert persisted_listing.status is BookStatus.AVAILABLE

    _register_and_login(client, "another-student")
    unauthorized = client.post(f"/books/{listing.listing_id}/sold")
    assert unauthorized.status_code == 403
    assert b"Only the seller" in unauthorized.data
    persisted_listing = services.listing_service.get_listing(listing.listing_id)
    assert persisted_listing is not None
    assert persisted_listing.status is BookStatus.AVAILABLE

    client.post("/logout")
    client.post(
        "/login",
        data={"username": "seller", "password": "secure-password"},
    )
    sold = client.post(f"/books/{listing.listing_id}/sold")
    assert sold.status_code == 302
    persisted_listing = services.listing_service.get_listing(listing.listing_id)
    assert persisted_listing is not None
    assert persisted_listing.status is BookStatus.SOLD
    assert b"Sold" in client.get("/books").data


def test_unlisted_book_is_only_visible_in_its_sellers_browse_view(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Unlisted title",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "10",
        },
    )
    listing = services.listing_service.list_listings()[0]
    services.listing_service.set_listing_visibility(
        listing.listing_id,
        listing.seller_id,
        False,
    )

    client.post("/logout")
    _register_and_login(client, "another-student")
    assert b"Unlisted title" not in client.get("/books").data

    client.post("/logout")
    client.post(
        "/login",
        data={"username": "seller", "password": "secure-password"},
    )
    assert b"Unlisted title" in client.get("/books").data


def test_offers_page_tabs_and_received_read_behavior(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Tabbed offer book",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "20",
        },
    )
    listing = services.listing_service.list_listings()[0]
    client.post("/logout")
    _register_and_login(client, "buyer")
    buyer_id = _get_buyer_id(client, services)
    services.offer_service.create_offer(
        listing.listing_id,
        buyer_id,
        "Interested",
    )
    client.post("/logout")
    _login(client, "seller")

    received_page = client.get("/offers", query_string={"tab": "received"})
    assert received_page.status_code == 200
    assert b'aria-selected="true"' in received_page.data
    assert b"Tabbed offer book" in received_page.data
    assert b"Received" in received_page.data
    assert b"Sent" in received_page.data
    assert services.offer_service.unread_received_count("seller") == 0

    sent_page = client.get("/offers", query_string={"tab": "sent"})
    assert sent_page.status_code == 200
    assert b"No sent offers yet" in sent_page.data

    unknown_tab = client.get("/offers", query_string={"tab": "unknown"})
    assert b"No received offers yet" not in unknown_tab.data


def test_offer_submission_requires_login_and_inbox_is_seller_only(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Offerable book",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "30",
        },
    )
    listing = services.listing_service.list_listings()[0]

    client.post("/logout")
    unauthenticated = client.post(
        f"/books/{listing.listing_id}/offer",
        data={"message_text": "Interested", "proposed_price": "25"},
    )
    assert unauthenticated.status_code == 302
    assert unauthenticated.headers["Location"].endswith("/login")

    _register_and_login(client, "buyer")
    invalid_offer = client.post(
        f"/books/{listing.listing_id}/offer",
        data={"message_text": " ", "proposed_price": "25"},
    )
    assert invalid_offer.status_code == 400
    assert b"Message is required" in invalid_offer.data

    sent = client.post(
        f"/books/{listing.listing_id}/offer",
        data={
            "message_text": "Would you accept my offer?",
            "proposed_price": "25.50",
        },
    )
    assert sent.status_code == 302
    assert b"Would you accept my offer?" not in client.get("/offers").data

    client.post("/logout")
    _login(client, "seller")
    seller_books = client.get("/books")
    assert b'aria-label="1 unread offer"' in seller_books.data
    assert b"1 new" in seller_books.data

    inbox = client.get("/offers")
    assert b"Would you accept my offer?" in inbox.data
    assert b"buyer" in inbox.data
    assert b"25.50" in inbox.data
    assert "25.50 €".encode() in inbox.data
    assert b"Offerable book" in inbox.data
    assert b"unread offers" not in inbox.data
    assert b"1 new offer" not in client.get("/books").data


def test_offer_submission_rejects_own_hidden_and_sold_listings(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Restricted book",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "30",
        },
    )
    listing = services.listing_service.list_listings()[0]

    self_offer = client.post(
        f"/books/{listing.listing_id}/offer",
        data={"message_text": "My own book"},
    )
    assert self_offer.status_code == 403

    services.listing_service.set_listing_visibility(
        listing.listing_id,
        listing.seller_id,
        False,
    )
    client.post("/logout")
    _register_and_login(client, "buyer")
    hidden_offer = client.post(
        f"/books/{listing.listing_id}/offer",
        data={"message_text": "Interested"},
    )
    assert hidden_offer.status_code == 409

    client.post("/logout")
    _login(client, "seller")
    services.listing_service.set_listing_visibility(
        listing.listing_id,
        listing.seller_id,
        True,
    )
    client.post(f"/books/{listing.listing_id}/sold")
    client.post("/logout")
    _login(client, "buyer")
    sold_offer = client.post(
        f"/books/{listing.listing_id}/offer",
        data={"message_text": "Interested"},
    )
    assert sold_offer.status_code == 409


def test_seller_can_unlist_and_relist_from_book_page(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Visibility book",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "30",
        },
    )
    listing = services.listing_service.list_listings()[0]
    assert b"Unlist book" in client.get("/books").data
    assert b"data-confirm-unlist" in client.get("/books").data

    hidden = client.post(
        f"/books/{listing.listing_id}/visibility",
        data={"is_listed": "false"},
    )
    assert hidden.status_code == 302
    seller_page = client.get("/books")
    assert b"Visibility book" in seller_page.data
    assert b"Unlisted" in seller_page.data
    assert b"List book again" in seller_page.data

    client.post("/logout")
    _register_and_login(client, "another-student")
    assert b"Visibility book" not in client.get("/books").data
    unauthorized = client.post(
        f"/books/{listing.listing_id}/visibility",
        data={"is_listed": "true"},
    )
    assert unauthorized.status_code == 403

    client.post("/logout")
    _login(client, "seller")
    relisted = client.post(
        f"/books/{listing.listing_id}/visibility",
        data={"is_listed": "true"},
    )
    assert relisted.status_code == 302
    client.post("/logout")
    _login(client, "another-student")
    assert b"Visibility book" in client.get("/books").data


def test_seller_can_edit_and_delete_listing(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Original title",
            "author": "Old author",
            "condition": "Good",
            "asking_price": "20",
        },
    )
    listing = services.listing_service.list_listings()[0]

    edit_page = client.get(f"/books/{listing.listing_id}/edit")
    assert edit_page.status_code == 200
    assert b"Original title" in edit_page.data

    edited = client.post(
        f"/books/{listing.listing_id}/edit",
        data={
            "title": "Updated title",
            "author": "New author",
            "condition": "Fair",
            "asking_price": "18.50",
        },
    )
    assert edited.status_code == 302
    persisted = services.listing_service.get_listing(listing.listing_id)
    assert persisted is not None
    assert persisted.title == "Updated title"
    assert persisted.asking_price == Decimal("18.50")

    client.post("/logout")
    _register_and_login(client, "other-student")
    unauthorized_edit = client.get(f"/books/{listing.listing_id}/edit")
    assert unauthorized_edit.status_code == 403
    unauthorized_delete = client.post(f"/books/{listing.listing_id}/delete")
    assert unauthorized_delete.status_code == 403
    assert services.listing_service.get_listing(listing.listing_id) is not None

    client.post("/logout")
    _login(client, "seller")
    deleted = client.post(f"/books/{listing.listing_id}/delete")
    assert deleted.status_code == 302
    assert services.listing_service.get_listing(listing.listing_id) is None


def test_delete_confirmation_and_pending_offer_block(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Protected deletion",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "20",
        },
    )
    listing = services.listing_service.list_listings()[0]
    client.post("/logout")
    _register_and_login(client, "buyer")
    buyer_id = _get_buyer_id(client, services)
    offer = services.offer_service.create_offer(
        listing.listing_id,
        buyer_id,
        "Interested",
    )

    client.post("/logout")
    _login(client, "seller")
    blocked = client.post(f"/books/{listing.listing_id}/delete")
    assert blocked.status_code == 409
    assert b"pending offer" in blocked.data
    assert services.listing_service.get_listing(listing.listing_id) is not None

    confirm_page = client.get(f"/books/{listing.listing_id}/delete")
    assert confirm_page.status_code == 409

    services.offer_service.decline_offer(offer.offer_id, listing.seller_id)
    seller_page = client.get(f"/books/{listing.listing_id}/delete")
    assert seller_page.status_code == 200
    assert b"Permanently delete" in seller_page.data

    deleted = client.post(f"/books/{listing.listing_id}/delete")
    assert deleted.status_code == 302
    assert services.listing_service.get_listing(listing.listing_id) is None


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
    buyer = services.student_access_service.register("buyer", "secure-password")
    offer = Offer(
        offer_id="offer-1",
        listing_id=sold_listing.listing_id,
        sender_id=buyer.student_id,
        message_text="Would you accept this offer?",
        proposed_price=None,
        created_at=clock.current_time,
    )
    services.offer_repository.add(offer)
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
    assert services.offer_repository.list_for_listing(sold_listing.listing_id) == ()


def test_seller_can_accept_or_decline_offer(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Offer lifecycle",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "30",
        },
    )
    listing = services.listing_service.list_listings()[0]
    client.post("/logout")
    _register_and_login(client, "buyer")
    offer = services.offer_service.create_offer(
        listing.listing_id,
        _get_buyer_id(client, services),
        "Interested",
    )

    client.post("/logout")
    _login(client, "seller")
    inbox = client.get("/offers")
    assert b"Accept offer" in inbox.data
    accepted = client.post(f"/offers/{offer.offer_id}/accept")
    assert accepted.status_code == 302
    persisted_offer = services.offer_repository.get(offer.offer_id)
    assert persisted_offer is not None
    assert persisted_offer.status is OfferStatus.ACCEPTED
    persisted_listing = services.listing_service.get_listing(listing.listing_id)
    assert persisted_listing is not None
    assert persisted_listing.status is BookStatus.SOLD


def _get_buyer_id(
    client: FlaskClient,
    services: ApplicationServices,
) -> str:
    with client.session_transaction() as browser_session:
        student_id = browser_session["student_id"]
    assert isinstance(student_id, str)
    return student_id


def test_buyer_can_view_and_withdraw_sent_offer(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Buyer inbox book",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "20",
        },
    )
    listing = services.listing_service.list_listings()[0]
    client.post("/logout")
    _register_and_login(client, "buyer")
    buyer_id = _get_buyer_id(client, services)
    offer = services.offer_service.create_offer(
        listing.listing_id,
        buyer_id,
        "Interested",
    )

    sent_redirect = client.get("/offers/sent")
    assert sent_redirect.status_code == 302
    assert "tab=sent" in sent_redirect.headers["Location"]
    sent_page = client.get(sent_redirect.headers["Location"])
    assert sent_page.status_code == 200
    assert b"Buyer inbox book" in sent_page.data
    assert b"Withdraw offer" in sent_page.data

    withdrawn = client.post(f"/offers/{offer.offer_id}/withdraw")
    assert withdrawn.status_code == 302
    persisted = services.offer_repository.get(offer.offer_id)
    assert persisted is not None
    assert persisted.status is OfferStatus.WITHDRAWN


def test_browse_filters_and_pagination_are_rendered(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    _register_and_login(client, "seller")
    client.post(
        "/books/new",
        data={
            "title": "Searchable Algorithms",
            "author": "Ada Author",
            "condition": "Good",
            "asking_price": "25",
        },
    )
    page = client.get(
        "/books",
        query_string={
            "q": "ada",
            "status": "available",
            "condition": "Good",
            "sort": "price_low",
        },
    )
    assert page.status_code == 200
    assert b"Searchable Algorithms" in page.data
    assert b'name="q"' in page.data
    assert b'name="status"' in page.data

    no_results = client.get("/books", query_string={"q": "not-present"})
    assert b"No matching books" in no_results.data
    assert b"Reset" in no_results.data

    invalid_filters = client.get(
        "/books",
        query_string={"min_price": "30", "max_price": "20"},
    )
    assert invalid_filters.status_code == 200
    assert b"Minimum price cannot exceed maximum price" in invalid_filters.data


def test_templates_and_static_assets_are_served(client: FlaskClient) -> None:
    assert client.get("/").status_code == 302
    assert client.get("/static/styles.css").status_code == 200
    assert client.get("/static/app.js").status_code == 200


def test_state_changing_post_requires_a_valid_csrf_token(
    client: FlaskClient,
) -> None:
    missing_token = client.open(
        "/register",
        method="POST",
        data={"username": "csrf-user", "password": "secure-password"},
    )
    assert missing_token.status_code == 400
    assert b"session token is missing or invalid" in missing_token.data

    with client.session_transaction() as browser_session:
        browser_session["_csrf_token"] = "valid-session-token"
    invalid_token = client.open(
        "/register",
        method="POST",
        data={
            "username": "csrf-user",
            "password": "secure-password",
            "_csrf_token": "wrong-session-token",
        },
    )
    assert invalid_token.status_code == 400

    valid_registration = client.open(
        "/register",
        method="POST",
        data={
            "username": "csrf-user",
            "password": "secure-password",
            "_csrf_token": "valid-session-token",
        },
    )
    assert valid_registration.status_code == 302


def test_csrf_token_is_scoped_to_the_browser_session(
    app: Flask,
) -> None:
    first_client = app.test_client()
    second_client = app.test_client()

    first_client.get("/account", query_string={"tab": "register"})
    second_client.get("/account", query_string={"tab": "register"})
    with first_client.session_transaction() as first_session:
        first_token = first_session["_csrf_token"]
    with second_client.session_transaction() as second_session:
        second_token = second_session["_csrf_token"]

    assert first_token != second_token
    cross_session_post = first_client.open(
        "/register",
        method="POST",
        data={
            "username": "cross-session",
            "password": "secure-password",
            "_csrf_token": second_token,
        },
    )
    assert cross_session_post.status_code == 400


def test_all_post_forms_render_a_csrf_field(
    client: FlaskClient,
    services: ApplicationServices,
) -> None:
    assert b'name="_csrf_token"' in client.get("/account", query_string={"tab": "register"}).data
    assert b'name="_csrf_token"' in client.get("/account", query_string={"tab": "login"}).data

    _register_and_login(client, "seller")
    assert b'name="_csrf_token"' in client.get("/books/new").data
    client.post(
        "/books/new",
        data={
            "title": "CSRF listing",
            "author": "A. Writer",
            "condition": "Good",
            "asking_price": "20",
        },
    )
    listing = services.listing_service.list_listings(viewer_id=None)[0]
    assert b'name="_csrf_token"' in client.get("/books").data

    client.post("/logout")
    _register_and_login(client, "buyer")
    assert b'name="_csrf_token"' in client.get(
        f"/books/{listing.listing_id}/offer"
    ).data


def test_session_cookie_security_defaults_and_https_override(
    app: Flask,
    tmp_path: Path,
) -> None:
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert app.config["SESSION_COOKIE_SECURE"] is False

    secure_app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secure-cookie-key",
            "DATABASE_PATH": tmp_path / "secure.sqlite3",
            "SESSION_COOKIE_SECURE": True,
        }
    )
    secure_client = secure_app.test_client()
    with secure_client.session_transaction() as browser_session:
        browser_session["student_id"] = "test-student"
    response = secure_client.get("/books")
    set_cookie = response.headers.get("Set-Cookie", "")
    assert "HttpOnly" in set_cookie
    assert "SameSite=Lax" in set_cookie
    assert "Secure" in set_cookie
