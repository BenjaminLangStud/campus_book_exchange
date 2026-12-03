"""Offer submission and management routes."""

from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from campus_book_exchange.models import Student
from campus_book_exchange.services import (
    InvalidOfferError,
    ListingNotFoundError,
    OfferListingUnavailableError,
    OfferNotFoundError,
    OfferOwnershipError,
    OfferSelfSubmissionError,
    OfferStatusTransitionError,
)

from .common import get_services, require_current_student

offers = Blueprint("offers", __name__)
RouteResponse = Response | str | tuple[str, int]


@offers.route("/books/<listing_id>/offer", methods=["GET", "POST"])
def make_offer(listing_id: str) -> RouteResponse:
    """Send an offer message to the owner of an available listed book."""
    student = require_current_student()
    if student is None:
        return redirect(url_for("auth.login"))

    offer_service = get_services().offer_service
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
        return redirect(url_for("books.list_books"))

    return render_template("offer.html", listing=listing)


@offers.get("/offers")
def received_offers() -> RouteResponse:
    """Show received and sent offers on one tab-style page."""
    student = require_current_student()
    if student is None:
        return redirect(url_for("auth.login"))

    services = get_services()
    tab = request.args.get("tab", "received")
    if tab not in {"received", "sent"}:
        tab = "received"

    received_offers_with_senders: list[
        tuple[object, Student | None, object]
    ] = []
    sent_offers_with_listings: list[tuple[object, object]] = []

    if tab == "received":
        received = services.offer_service.list_received_offers(student.student_id)
        services.offer_service.mark_received_as_read(student.student_id)
        received_offers_with_senders = [
            (
                offer,
                services.student_access_service.get_student_by_id(offer.sender_id),
                services.listing_service.get_listing(offer.listing_id),
            )
            for offer in received
        ]
    else:
        sent = services.offer_service.list_sent_offers(student.student_id)
        sent_offers_with_listings = [
            (
                offer,
                services.listing_service.get_listing(offer.listing_id),
            )
            for offer in sent
        ]
    return render_template(
        "offers.html",
        offers_tab=tab,
        received_offers=received_offers_with_senders,
        sent_offers=sent_offers_with_listings,
    )


@offers.post("/offers/<offer_id>/accept")
def accept_offer(offer_id: str) -> RouteResponse:
    """Accept a pending offer when requested by the listing seller."""
    student = require_current_student()
    if student is None:
        return redirect(url_for("auth.login"))
    try:
        get_services().offer_service.accept_offer(offer_id, student.student_id)
    except OfferNotFoundError as error:
        return render_template("error.html", message=str(error)), 404
    except OfferOwnershipError as error:
        return render_template("error.html", message=str(error)), 403
    except OfferStatusTransitionError as error:
        return render_template("error.html", message=str(error)), 409
    except OfferListingUnavailableError as error:
        return render_template("error.html", message=str(error)), 409
    flash("The offer was accepted and the book was marked sold.", "success")
    return redirect(url_for("offers.received_offers", tab="received"))


@offers.post("/offers/<offer_id>/decline")
def decline_offer(offer_id: str) -> RouteResponse:
    """Decline a pending offer when requested by the listing seller."""
    student = require_current_student()
    if student is None:
        return redirect(url_for("auth.login"))
    try:
        get_services().offer_service.decline_offer(offer_id, student.student_id)
    except OfferNotFoundError as error:
        return render_template("error.html", message=str(error)), 404
    except OfferOwnershipError as error:
        return render_template("error.html", message=str(error)), 403
    except OfferStatusTransitionError as error:
        return render_template("error.html", message=str(error)), 409
    flash("The offer was declined.", "success")
    return redirect(url_for("offers.received_offers", tab="received"))


@offers.get("/offers/sent")
def sent_offers() -> RouteResponse:
    """Compatibility redirect to the Sent tab."""
    return redirect(url_for("offers.received_offers", tab="sent"))


@offers.post("/offers/<offer_id>/withdraw")
def withdraw_offer(offer_id: str) -> RouteResponse:
    """Withdraw a pending offer when requested by the sender."""
    student = require_current_student()
    if student is None:
        return redirect(url_for("auth.login"))
    try:
        get_services().offer_service.withdraw_offer(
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
    return redirect(url_for("offers.received_offers", tab="sent"))
