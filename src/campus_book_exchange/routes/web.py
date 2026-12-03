"""Browser routes for student accounts and book listings."""

from typing import cast
from urllib.parse import urlsplit

from flask import (
    Blueprint,
    Response,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from campus_book_exchange.models import Student
from campus_book_exchange.csrf import rotate_csrf_token
from campus_book_exchange.services import (
    ApplicationServices,
    InvalidOfferError,
    InvalidCredentialsError,
    InvalidListingError,
    InvalidListingQueryError,
    InvalidStudentError,
    ListingAlreadySoldError,
    ListingNotFoundError,
    ListingOwnershipError,
    ListingPendingOffersError,
    OfferListingUnavailableError,
    OfferNotFoundError,
    OfferOwnershipError,
    OfferSelfSubmissionError,
    OfferStatusTransitionError,
    StudentAlreadyExistsError,
)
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

web = Blueprint("web", __name__)
RouteResponse = Response | str | tuple[str, int]


def _services() -> ApplicationServices:
    return cast(
        ApplicationServices,
        current_app.extensions["campus_book_exchange"],
    )


def _current_student() -> Student | None:
    return _services().student_access_service.get_authenticated_student(session)


def _require_student() -> Student | None:
    student = _current_student()
    if student is None:
        flash("Log in to manage your book listings.", "error")
    return student


def _safe_redirect_target(target: str | None) -> str | None:
    if not target or not target.startswith("/") or target.startswith("//"):
        return None
    if "\\" in target or any(ord(character) < 32 for character in target):
        return None
    parsed_target = urlsplit(target)
    if (
        parsed_target.scheme
        or parsed_target.netloc
        or not parsed_target.path.startswith("/")
    ):
        return None
    return target


@web.app_context_processor
def inject_current_student() -> dict[str, Student | int | None]:
    """Make the current student available to shared templates."""
    student = _current_student()
    unread_offer_count = (
        _services().offer_service.unread_received_count(student.student_id)
        if student is not None
        else 0
    )
    return {
        "current_student": student,
        "unread_offer_count": unread_offer_count,
        "username_min_length": MIN_USERNAME_LENGTH,
        "username_max_length": MAX_USERNAME_LENGTH,
        "password_min_length": MIN_PASSWORD_LENGTH,
        "password_max_length": MAX_PASSWORD_LENGTH,
        "title_max_length": MAX_TITLE_LENGTH,
        "author_max_length": MAX_AUTHOR_LENGTH,
        "condition_max_length": MAX_CONDITION_LENGTH,
        "message_max_length": MAX_MESSAGE_LENGTH,
    }


@web.get("/")
def index() -> Response:
    """Redirect visitors to the current book listings."""
    return redirect(url_for("web.list_books"))


@web.get("/account")
def account() -> RouteResponse:
    """Show the login and registration tabs in one account page."""
    if _current_student() is not None:
        return redirect(url_for("web.list_books"))
    tab = request.args.get("tab", "login")
    if tab not in {"login", "register"}:
        tab = "login"
    return render_template(
        "account.html",
        account_tab=tab,
        redirect_target=_safe_redirect_target(request.args.get("next")),
    )


@web.route("/register", methods=["GET", "POST"])
def register() -> RouteResponse:
    """Register a student account."""
    if request.method == "POST":
        try:
            _services().student_access_service.register(
                request.form.get("username", ""),
                request.form.get("password", ""),
            )
        except (InvalidStudentError, StudentAlreadyExistsError) as error:
            flash(str(error), "error")
            return render_template(
                "account.html",
                account_tab="register",
                redirect_target=_safe_redirect_target(
                    request.args.get("next")
                ),
            ), 400

        flash("Account created. Log in to continue.", "success")
        next_target = _safe_redirect_target(request.args.get("next"))
        if next_target:
            return redirect(
                url_for("web.account", tab="login", next=next_target)
            )
        return redirect(url_for("web.account", tab="login"))

    return redirect(
        url_for(
            "web.account",
            tab="register",
            next=request.args.get("next"),
        )
    )


@web.route("/login", methods=["GET", "POST"])
def login() -> RouteResponse:
    """Authenticate a student and start their session."""
    redirect_target = _safe_redirect_target(request.args.get("next"))
    if request.method == "POST":
        session.clear()
        try:
            _services().student_access_service.login(
                request.form.get("username", ""),
                request.form.get("password", ""),
                session,
            )
        except InvalidCredentialsError as error:
            flash(str(error), "error")
            return render_template(
                "account.html",
                account_tab="login",
                redirect_target=redirect_target,
            ), 401

        flash("You are now logged in.", "success")
        return redirect(redirect_target or url_for("web.list_books"))

    if _current_student() is not None:
        return redirect(redirect_target or url_for("web.list_books"))
    return redirect(
        url_for(
            "web.account",
            tab="login",
            next=request.args.get("next"),
        )
    )


@web.post("/logout")
def logout() -> Response:
    """End the current student session."""
    _services().student_access_service.logout(session)
    rotate_csrf_token(session)
    flash("You are now logged out.", "success")
    return redirect(url_for("web.list_books"))


@web.get("/books")
def list_books() -> str:
    """Show all available and not-yet-expired sold listings."""
    student = _current_student()
    services = _services()
    search = request.args.get("q", "").strip()
    status = request.args.get("status", "all").strip()
    condition = request.args.get("condition", "").strip()
    minimum_price = request.args.get("min_price", "").strip()
    maximum_price = request.args.get("max_price", "").strip()
    sort = request.args.get("sort", "newest").strip()
    try:
        page_number = int(request.args.get("page", "1"))
    except (TypeError, ValueError):
        page_number = 1

    try:
        listing_page = services.listing_service.browse_listings(
            viewer_id=student.student_id if student is not None else None,
            search=search,
            status=status,
            condition=condition,
            minimum_price=minimum_price,
            maximum_price=maximum_price,
            sort=sort,
            page=page_number,
        )
    except InvalidListingQueryError as error:
        flash(str(error), "error")
        listing_page = services.listing_service.browse_listings(
            viewer_id=student.student_id if student is not None else None,
        )
    listings = listing_page.listings
    unread_offer_counts = (
        {
            listing.listing_id: services.offer_service.unread_for_listing(
                listing.listing_id,
                student.student_id,
            )
            for listing in listings
            if listing.seller_id == student.student_id
        }
        if student is not None
        else {}
    )
    pending_offer_counts = (
        {
            listing.listing_id: services.listing_service.pending_offer_count(
                listing.listing_id
            )
            for listing in listings
            if listing.seller_id == student.student_id
        }
        if student is not None
        else {}
    )
    return render_template(
        "books.html",
        listings=listings,
        unread_offer_counts=unread_offer_counts,
        pending_offer_counts=pending_offer_counts,
        listing_page=listing_page,
        search=search,
        status=status,
        condition=condition,
        minimum_price=minimum_price,
        maximum_price=maximum_price,
        sort=sort,
    )


@web.route("/books/new", methods=["GET", "POST"])
def new_book() -> RouteResponse:
    """Create a listing for the authenticated student."""
    student = _require_student()
    if student is None:
        return redirect(url_for("web.login"))

    if request.method == "POST":
        try:
            _services().listing_service.create_listing(
                title=request.form.get("title", ""),
                author=request.form.get("author", ""),
                condition=request.form.get("condition", ""),
                asking_price=request.form.get("asking_price", ""),
                seller_id=student.student_id,
            )
        except InvalidListingError as error:
            flash(str(error), "error")
            return render_template("new_book.html"), 400

        flash("Your book listing has been created.", "success")
        return redirect(url_for("web.list_books"))

    return render_template("new_book.html")


@web.route("/books/<listing_id>/edit", methods=["GET", "POST"])
def edit_book(listing_id: str) -> RouteResponse:
    """Edit editable listing fields when requested by the owner."""
    student = _require_student()
    if student is None:
        return redirect(url_for("web.login"))

    listing_service = _services().listing_service
    listing = listing_service.get_listing(listing_id)
    if listing is None:
        return render_template(
            "error.html",
            message="The requested book listing was not found.",
        ), 404

    if request.method == "POST":
        try:
            listing_service.update_listing(
                listing_id=listing_id,
                seller_id=student.student_id,
                title=request.form.get("title", ""),
                author=request.form.get("author", ""),
                condition=request.form.get("condition", ""),
                asking_price=request.form.get("asking_price", ""),
            )
        except ListingNotFoundError as error:
            return render_template("error.html", message=str(error)), 404
        except ListingOwnershipError as error:
            return render_template("error.html", message=str(error)), 403
        except InvalidListingError as error:
            flash(str(error), "error")
            return render_template("edit_book.html", listing=listing), 400

        flash("Your book listing has been updated.", "success")
        return redirect(url_for("web.list_books"))

    if listing.seller_id != student.student_id:
        return render_template(
            "error.html",
            message="Only the seller can edit this book.",
        ), 403
    return render_template("edit_book.html", listing=listing)


@web.get("/books/<listing_id>/delete")
def confirm_delete_book(listing_id: str) -> RouteResponse:
    """Show a deliberate permanent-deletion confirmation to the owner."""
    student = _require_student()
    if student is None:
        return redirect(url_for("web.login"))
    listing_service = _services().listing_service
    listing = listing_service.get_listing(listing_id)
    if listing is None:
        return render_template(
            "error.html",
            message="The requested book listing was not found.",
        ), 404
    if listing.seller_id != student.student_id:
        return render_template(
            "error.html",
            message="Only the seller can delete this book.",
        ), 403
    pending_count = listing_service.pending_offer_count(listing_id)
    if pending_count > 0:
        return render_template(
            "error.html",
            message=(
                f"This listing has {pending_count} pending "
                f"{'offer' if pending_count == 1 else 'offers'} "
                "and cannot be deleted yet."
            ),
        ), 409
    return render_template("delete_book.html", listing=listing)


@web.post("/books/<listing_id>/delete")
def delete_book(listing_id: str) -> RouteResponse:
    """Permanently delete a listing when requested by its owner."""
    student = _require_student()
    if student is None:
        return redirect(url_for("web.login"))

    try:
        _services().listing_service.delete_listing(
            listing_id,
            student.student_id,
        )
    except ListingNotFoundError as error:
        return render_template("error.html", message=str(error)), 404
    except ListingOwnershipError as error:
        return render_template("error.html", message=str(error)), 403
    except ListingPendingOffersError as error:
        return render_template("error.html", message=str(error)), 409

    flash("Your book listing has been deleted.", "success")
    return redirect(url_for("web.list_books"))


@web.post("/books/<listing_id>/sold")
def mark_book_sold(listing_id: str) -> RouteResponse:
    """Mark a listing sold when requested by its owner."""
    student = _require_student()
    if student is None:
        return redirect(url_for("web.login"))

    listing_service = _services().listing_service
    try:
        listing_service.mark_as_sold(listing_id, student.student_id)
    except ListingNotFoundError as error:
        return render_template("error.html", message=str(error)), 404
    except ListingOwnershipError as error:
        return render_template("error.html", message=str(error)), 403
    except ListingAlreadySoldError as error:
        return render_template("error.html", message=str(error)), 409

    flash("Your book has been marked as sold.", "success")
    return redirect(url_for("web.list_books"))


@web.route("/books/<listing_id>/offer", methods=["GET", "POST"])
def make_offer(listing_id: str) -> RouteResponse:
    """Send an offer message to the owner of an available listed book."""
    student = _require_student()
    if student is None:
        return redirect(url_for("web.login"))

    offer_service = _services().offer_service
    try:
        listing = offer_service.get_offer_target(listing_id, student.student_id)
    except ListingNotFoundError as error:
        return render_template("error.html", message=str(error)), 404
    except OfferSelfSubmissionError as error:
        return render_template("error.html", message=str(error)), 403
    except OfferListingUnavailableError as error:
        return render_template("error.html", message=str(error)), 409

    if request.method == "POST":
        try:
            offer_service.create_offer(
                listing_id=listing_id,
                sender_id=student.student_id,
                message_text=request.form.get("message_text", ""),
                proposed_price=request.form.get("proposed_price", ""),
            )
        except InvalidOfferError as error:
            flash(str(error), "error")
            return render_template("offer.html", listing=listing), 400
        except ListingNotFoundError as error:
            return render_template("error.html", message=str(error)), 404
        except OfferSelfSubmissionError as error:
            return render_template("error.html", message=str(error)), 403
        except OfferListingUnavailableError as error:
            return render_template("error.html", message=str(error)), 409

        flash("Your offer has been sent to the seller.", "success")
        return redirect(url_for("web.list_books"))

    return render_template("offer.html", listing=listing)


@web.get("/offers")
def received_offers() -> RouteResponse:
    """Show received and sent offers on one tab-style page."""
    student = _require_student()
    if student is None:
        return redirect(url_for("web.login"))

    services = _services()
    tab = request.args.get("tab", "received")
    if tab not in {"received", "sent"}:
        tab = "received"

    received_offers_with_senders: list[
        tuple[object, Student | None, object]
    ] = []
    sent_offers_with_listings: list[tuple[object, object]] = []

    if tab == "received":
        offers = services.offer_service.list_received_offers(student.student_id)
        services.offer_service.mark_received_as_read(student.student_id)
        received_offers_with_senders = [
            (
                offer,
                services.student_access_service.get_student_by_id(offer.sender_id),
                services.listing_service.get_listing(offer.listing_id),
            )
            for offer in offers
        ]
    else:
        offers = services.offer_service.list_sent_offers(student.student_id)
        sent_offers_with_listings = [
            (
                offer,
                services.listing_service.get_listing(offer.listing_id),
            )
            for offer in offers
        ]
    return render_template(
        "offers.html",
        offers_tab=tab,
        received_offers=received_offers_with_senders,
        sent_offers=sent_offers_with_listings,
    )


@web.post("/offers/<offer_id>/accept")
def accept_offer(offer_id: str) -> RouteResponse:
    """Accept a pending offer when requested by the listing seller."""
    student = _require_student()
    if student is None:
        return redirect(url_for("web.login"))
    try:
        _services().offer_service.accept_offer(offer_id, student.student_id)
    except OfferNotFoundError as error:
        return render_template("error.html", message=str(error)), 404
    except OfferOwnershipError as error:
        return render_template("error.html", message=str(error)), 403
    except OfferStatusTransitionError as error:
        return render_template("error.html", message=str(error)), 409
    except OfferListingUnavailableError as error:
        return render_template("error.html", message=str(error)), 409
    flash("The offer was accepted and the book was marked sold.", "success")
    return redirect(url_for("web.received_offers", tab="received"))


@web.post("/offers/<offer_id>/decline")
def decline_offer(offer_id: str) -> RouteResponse:
    """Decline a pending offer when requested by the listing seller."""
    student = _require_student()
    if student is None:
        return redirect(url_for("web.login"))
    try:
        _services().offer_service.decline_offer(offer_id, student.student_id)
    except OfferNotFoundError as error:
        return render_template("error.html", message=str(error)), 404
    except OfferOwnershipError as error:
        return render_template("error.html", message=str(error)), 403
    except OfferStatusTransitionError as error:
        return render_template("error.html", message=str(error)), 409
    flash("The offer was declined.", "success")
    return redirect(url_for("web.received_offers", tab="received"))


@web.get("/offers/sent")
def sent_offers() -> RouteResponse:
    """Compatibility redirect to the Sent tab."""
    return redirect(url_for("web.received_offers", tab="sent"))


@web.post("/offers/<offer_id>/withdraw")
def withdraw_offer(offer_id: str) -> RouteResponse:
    """Withdraw a pending offer when requested by the sender."""
    student = _require_student()
    if student is None:
        return redirect(url_for("web.login"))
    try:
        _services().offer_service.withdraw_offer(
            offer_id,
            student.student_id,
        )
    except OfferNotFoundError as error:
        return render_template("error.html", message=str(error)), 404
    except OfferOwnershipError as error:
        return render_template("error.html", message=str(error)), 403
    except OfferStatusTransitionError as error:
        return render_template("error.html", message=str(error)), 409
    flash("Your offer was withdrawn.", "success")
    return redirect(url_for("web.received_offers", tab="sent"))


@web.post("/books/<listing_id>/visibility")
def update_listing_visibility(listing_id: str) -> RouteResponse:
    """List or unlist a book when requested by its owner."""
    student = _require_student()
    if student is None:
        return redirect(url_for("web.login"))

    is_listed_value = request.form.get("is_listed", "")
    if is_listed_value not in {"true", "false"}:
        return render_template(
            "error.html",
            message="Listing visibility must be specified.",
        ), 400

    try:
        _services().listing_service.set_listing_visibility(
            listing_id,
            student.student_id,
            is_listed_value == "true",
        )
    except ListingNotFoundError as error:
        return render_template("error.html", message=str(error)), 404
    except ListingOwnershipError as error:
        return render_template("error.html", message=str(error)), 403

    flash(
        "Your book is now listed." if is_listed_value == "true"
        else "Your book is now unlisted.",
        "success",
    )
    return redirect(url_for("web.list_books"))
