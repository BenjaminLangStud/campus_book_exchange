"""Book browsing and listing-management routes."""

from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from campus_book_exchange.services import (
    InvalidListingError,
    InvalidListingQueryError,
    ListingAlreadySoldError,
    ListingNotFoundError,
    ListingOwnershipError,
    ListingPendingOffersError,
)

from .common import get_current_student, get_services, require_current_student

books = Blueprint("books", __name__)
RouteResponse = Response | str | tuple[str, int]


@books.get("/")
def index() -> Response:
    """Redirect visitors to the current book listings."""
    return redirect(url_for("books.list_books"))


@books.get("/books")
def list_books() -> str:
    """Show all available and not-yet-expired sold listings."""
    student = get_current_student()
    services = get_services()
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


@books.route("/books/new", methods=["GET", "POST"])
def new_book() -> RouteResponse:
    """Create a listing for the authenticated student."""
    student = require_current_student()
    if student is None:
        return redirect(url_for("auth.login"))

    if request.method == "POST":
        try:
            get_services().listing_service.create_listing(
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
        return redirect(url_for("books.list_books"))

    return render_template("new_book.html")


@books.route("/books/<listing_id>/edit", methods=["GET", "POST"])
def edit_book(listing_id: str) -> RouteResponse:
    """Edit editable listing fields when requested by the owner."""
    student = require_current_student()
    if student is None:
        return redirect(url_for("auth.login"))

    listing_service = get_services().listing_service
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
        return redirect(url_for("books.list_books"))

    if listing.seller_id != student.student_id:
        return render_template(
            "error.html",
            message="Only the seller can edit this book.",
        ), 403
    return render_template("edit_book.html", listing=listing)


@books.get("/books/<listing_id>/delete")
def confirm_delete_book(listing_id: str) -> RouteResponse:
    """Show a deliberate permanent-deletion confirmation to the owner."""
    student = require_current_student()
    if student is None:
        return redirect(url_for("auth.login"))
    listing_service = get_services().listing_service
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


@books.post("/books/<listing_id>/delete")
def delete_book(listing_id: str) -> RouteResponse:
    """Permanently delete a listing when requested by its owner."""
    student = require_current_student()
    if student is None:
        return redirect(url_for("auth.login"))

    try:
        get_services().listing_service.delete_listing(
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
    return redirect(url_for("books.list_books"))


@books.post("/books/<listing_id>/sold")
def mark_book_sold(listing_id: str) -> RouteResponse:
    """Mark a listing sold when requested by its owner."""
    student = require_current_student()
    if student is None:
        return redirect(url_for("auth.login"))

    listing_service = get_services().listing_service
    try:
        listing_service.mark_as_sold(listing_id, student.student_id)
    except ListingNotFoundError as error:
        return render_template("error.html", message=str(error)), 404
    except ListingOwnershipError as error:
        return render_template("error.html", message=str(error)), 403
    except ListingAlreadySoldError as error:
        return render_template("error.html", message=str(error)), 409

    flash("Your book has been marked as sold.", "success")
    return redirect(url_for("books.list_books"))


@books.post("/books/<listing_id>/visibility")
def update_listing_visibility(listing_id: str) -> RouteResponse:
    """List or unlist a book when requested by its owner."""
    student = require_current_student()
    if student is None:
        return redirect(url_for("auth.login"))

    is_listed_value = request.form.get("is_listed", "")
    if is_listed_value not in {"true", "false"}:
        return render_template(
            "error.html",
            message="Listing visibility must be specified.",
        ), 400

    try:
        get_services().listing_service.set_listing_visibility(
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
    return redirect(url_for("books.list_books"))
