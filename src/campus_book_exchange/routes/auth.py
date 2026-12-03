"""Account and authentication routes."""

from urllib.parse import urlsplit

from flask import (
    Blueprint,
    Response,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from campus_book_exchange.csrf import rotate_csrf_token
from campus_book_exchange.services import (
    InvalidCredentialsError,
    InvalidStudentError,
    StudentAlreadyExistsError,
)

from .common import get_current_student, get_services

auth = Blueprint("auth", __name__)
RouteResponse = Response | str | tuple[str, int]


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


@auth.get("/account")
def account() -> RouteResponse:
    """Show the login and registration tabs in one account page."""
    if get_current_student() is not None:
        return redirect(url_for("books.list_books"))
    tab = request.args.get("tab", "login")
    if tab not in {"login", "register"}:
        tab = "login"
    return render_template(
        "account.html",
        account_tab=tab,
        redirect_target=_safe_redirect_target(request.args.get("next")),
    )


@auth.route("/register", methods=["GET", "POST"])
def register() -> RouteResponse:
    """Register a student account."""
    if request.method == "POST":
        try:
            get_services().student_access_service.register(
                request.form.get("username", ""),
                request.form.get("password", ""),
            )
        except (InvalidStudentError, StudentAlreadyExistsError) as error:
            flash(str(error), "error")
            return render_template(
                "account.html",
                account_tab="register",
                redirect_target=_safe_redirect_target(request.args.get("next")),
            ), 400

        flash("Account created. Log in to continue.", "success")
        next_target = _safe_redirect_target(request.args.get("next"))
        if next_target:
            return redirect(url_for("auth.account", tab="login", next=next_target))
        return redirect(url_for("auth.account", tab="login"))

    return redirect(
        url_for(
            "auth.account",
            tab="register",
            next=request.args.get("next"),
        )
    )


@auth.route("/login", methods=["GET", "POST"])
def login() -> RouteResponse:
    """Authenticate a student and start their session."""
    redirect_target = _safe_redirect_target(request.args.get("next"))
    if request.method == "POST":
        session.clear()
        try:
            get_services().student_access_service.login(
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
        return redirect(redirect_target or url_for("books.list_books"))

    if get_current_student() is not None:
        return redirect(redirect_target or url_for("books.list_books"))
    return redirect(
        url_for(
            "auth.account",
            tab="login",
            next=request.args.get("next"),
        )
    )


@auth.post("/logout")
def logout() -> Response:
    """End the current student session."""
    get_services().student_access_service.logout(session)
    rotate_csrf_token(session)
    flash("You are now logged out.", "success")
    return redirect(url_for("books.list_books"))
