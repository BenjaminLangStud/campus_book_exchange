"""Shared fixtures for application tests."""

import secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import cast

import pytest
from flask import Flask
from flask.testing import FlaskClient

from campus_book_exchange.app import create_app
from campus_book_exchange.services import ApplicationServices
from tests.helpers import MutableClock


@pytest.fixture
def clock() -> MutableClock:
    """Return a clock that tests can advance without waiting."""
    return MutableClock(datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc))


@pytest.fixture
def app(clock: MutableClock, tmp_path: Path) -> Flask:
    """Create an isolated Flask app and SQLite-backed services."""
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-only-session-key",
            "DATABASE_PATH": tmp_path / "test.sqlite3",
        },
        clock=clock,
    )


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    """Return a test client for the application."""
    return app.test_client()


@pytest.fixture
def services(app: Flask) -> ApplicationServices:
    """Return the application's service container."""
    return cast(ApplicationServices, app.extensions["campus_book_exchange"])


@pytest.fixture(autouse=True)
def add_csrf_tokens_to_test_post_requests(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Attach the session CSRF token to normal test-client POST calls."""
    original_post = FlaskClient.post

    def post_with_csrf(
        client: FlaskClient,
        *args: object,
        **kwargs: object,
    ) -> object:
        with client.session_transaction() as browser_session:
            token = browser_session.setdefault(
                "_csrf_token",
                secrets.token_urlsafe(32),
            )
        data = kwargs.get("data")
        if data is None:
            kwargs["data"] = {"_csrf_token": token}
        elif isinstance(data, dict):
            kwargs["data"] = {"_csrf_token": token, **data}
        return original_post(client, *args, **kwargs)

    monkeypatch.setattr(FlaskClient, "post", post_with_csrf)
