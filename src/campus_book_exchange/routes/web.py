"""Browser routes for student accounts and book listings."""

from typing import cast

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
from campus_book_exchange.services import (
    ApplicationServices,
    InvalidCredentialsError,
    InvalidListingError,
    InvalidStudentError,
    ListingAlreadySoldError,
    ListingNotFoundError,
    ListingOwnershipError,
    StudentAlreadyExistsError,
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


@web.app_context_processor
def inject_current_student() -> dict[str, Student | None]:
    """Make the current student available to shared templates."""
    return {"current_student": _current_student()}


@web.get("/")
def index() -> Response:
    """Redirect visitors to the current book listings."""
    return redirect(url_for("web.list_books"))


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
            return render_template("register.html"), 400

        flash("Account created. Log in to continue.", "success")
        return redirect(url_for("web.login"))

    return render_template("register.html")


@web.route("/login", methods=["GET", "POST"])
def login() -> RouteResponse:
    """Authenticate a student and start their session."""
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
            return render_template("login.html"), 401

        flash("You are now logged in.", "success")
        return redirect(url_for("web.list_books"))

    if _current_student() is not None:
        return redirect(url_for("web.list_books"))
    return render_template("login.html")


@web.post("/logout")
def logout() -> Response:
    """End the current student session."""
    _services().student_access_service.logout(session)
    flash("You are now logged out.", "success")
    return redirect(url_for("web.list_books"))


@web.get("/books")
def list_books() -> str:
    """Show all available and not-yet-expired sold listings."""
    return render_template(
        "books.html",
        listings=_services().listing_service.list_listings(),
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
