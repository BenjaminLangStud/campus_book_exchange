"""Student registration and session-aware authentication."""

from collections.abc import MutableMapping
from typing import Any
from uuid import uuid4

from werkzeug.security import check_password_hash, generate_password_hash

from campus_book_exchange.models import Student
from campus_book_exchange.repositories import StudentRepository

MIN_USERNAME_LENGTH = 2
MAX_USERNAME_LENGTH = 32
MIN_PASSWORD_LENGTH = 6
MAX_PASSWORD_LENGTH = 128


class InvalidStudentError(ValueError):
    """Raised when student registration data is invalid."""


class StudentAlreadyExistsError(ValueError):
    """Raised when a username is already registered."""


class InvalidCredentialsError(ValueError):
    """Raised when a username or password does not match an account."""


class StudentAccessService:
    """Manage in-memory student accounts and Flask-compatible sessions."""

    def __init__(self, repository: StudentRepository) -> None:
        self._repository = repository

    def register(self, username: str, password: str) -> Student:
        """Create a student account with a hashed password."""
        clean_username = self._validate_username(username)
        clean_password = self._validate_password(password)
        if self._repository.get_by_username(clean_username) is not None:
            raise StudentAlreadyExistsError("A student with this username already exists.")

        student = Student(
            student_id=str(uuid4()),
            username=clean_username,
            password_hash=generate_password_hash(clean_password),
        )
        self._repository.add(student)
        return student

    def login(
        self,
        username: str,
        password: str,
        session: MutableMapping[str, Any],
    ) -> Student:
        """Authenticate a student and store their ID in the session."""
        if (
            not isinstance(username, str)
            or not isinstance(password, str)
            or len(username.strip()) < MIN_USERNAME_LENGTH
            or len(username.strip()) > MAX_USERNAME_LENGTH
            or len(password) < MIN_PASSWORD_LENGTH
            or len(password) > MAX_PASSWORD_LENGTH
        ):
            raise InvalidCredentialsError("Username or password is incorrect.")
        student = (
            self._repository.get_by_username(username.strip())
            if isinstance(username, str)
            else None
        )
        if (
            student is None
            or not isinstance(password, str)
            or not check_password_hash(student.password_hash, password)
        ):
            raise InvalidCredentialsError("Username or password is incorrect.")

        session["student_id"] = student.student_id
        return student

    def logout(self, session: MutableMapping[str, Any]) -> None:
        """Remove the authenticated student ID from the session."""
        session.pop("student_id", None)

    def get_authenticated_student(
        self,
        session: MutableMapping[str, Any],
    ) -> Student | None:
        """Resolve the current session to a student account."""
        student_id = session.get("student_id")
        if not isinstance(student_id, str):
            return None
        student = self._repository.get_by_id(student_id)
        if student is None:
            session.pop("student_id", None)
        return student

    def get_student_by_id(self, student_id: str) -> Student | None:
        """Return a registered student by identifier, if present."""
        return self._repository.get_by_id(student_id)

    @staticmethod
    def _validate_username(value: str) -> str:
        clean_username = StudentAccessService._required_text(value, "Username")
        if len(clean_username) < MIN_USERNAME_LENGTH:
            raise InvalidStudentError(
                f"Username must be at least {MIN_USERNAME_LENGTH} characters."
            )
        if len(clean_username) > MAX_USERNAME_LENGTH:
            raise InvalidStudentError(
                f"Username must be {MAX_USERNAME_LENGTH} characters or fewer."
            )
        if any(ord(character) < 32 for character in clean_username):
            raise InvalidStudentError(
                "Username must not contain control characters."
            )
        return clean_username

    @staticmethod
    def _validate_password(value: str) -> str:
        clean_password = StudentAccessService._required_text(value, "Password")
        if len(clean_password) < MIN_PASSWORD_LENGTH:
            raise InvalidStudentError(
                f"Password must be at least {MIN_PASSWORD_LENGTH} characters."
            )
        if len(clean_password) > MAX_PASSWORD_LENGTH:
            raise InvalidStudentError(
                f"Password must be {MAX_PASSWORD_LENGTH} characters or fewer."
            )
        return clean_password

    @staticmethod
    def _required_text(value: str, field_name: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise InvalidStudentError(f"{field_name} is required.")
        return value.strip()
