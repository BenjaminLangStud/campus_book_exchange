"""Tests for account field validation and authentication."""

import pytest

from campus_book_exchange.repositories import InMemoryStudentRepository
from campus_book_exchange.services import (
    InvalidCredentialsError,
    InvalidStudentError,
    StudentAccessService,
)


def test_registration_accepts_two_letter_username_and_gentle_password_limit() -> None:
    service = StudentAccessService(InMemoryStudentRepository())

    student = service.register("Al", "secret")

    assert student.username == "Al"
    session: dict[str, object] = {}
    assert service.login("al", "secret", session).student_id == student.student_id
    assert session["student_id"] == student.student_id


@pytest.mark.parametrize(
    ("username", "password", "error"),
    [
        ("A", "secret", "Username"),
        ("A" * 33, "secret", "Username"),
        ("AB", " ", "Password"),
        ("AB", "short", "Password"),
        ("AB", "x" * 129, "Password"),
    ],
)
def test_registration_rejects_account_field_limits(
    username: str,
    password: str,
    error: str,
) -> None:
    service = StudentAccessService(InMemoryStudentRepository())

    with pytest.raises(InvalidStudentError, match=error):
        service.register(username, password)


def test_login_rejects_excessive_or_too_short_fields() -> None:
    service = StudentAccessService(InMemoryStudentRepository())
    student = service.register("Ab", "secret")
    session: dict[str, object] = {}

    with pytest.raises(InvalidCredentialsError):
        service.login("A", "secret", session)
    with pytest.raises(InvalidCredentialsError):
        service.login(student.username, "x" * 129, session)
