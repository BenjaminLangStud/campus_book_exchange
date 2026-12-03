"""Shared support for browser route blueprints."""

from typing import cast

from flask import Flask, current_app, flash, session

from campus_book_exchange.models import Student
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


def get_services() -> ApplicationServices:
    """Return the service container configured for the current application."""
    return cast(
        ApplicationServices,
        current_app.extensions["campus_book_exchange"],
    )


def get_current_student() -> Student | None:
    """Return the student authenticated in the current browser session."""
    return get_services().student_access_service.get_authenticated_student(session)


def require_current_student() -> Student | None:
    """Return the authenticated student or flash an actionable message."""
    student = get_current_student()
    if student is None:
        flash("Log in to manage your book listings.", "error")
    return student


def register_template_context(app: Flask) -> None:
    """Register values shared by every application template."""

    @app.context_processor
    def inject_current_student() -> dict[str, Student | int | None]:
        student = get_current_student()
        unread_offer_count = (
            get_services().offer_service.unread_received_count(student.student_id)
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
