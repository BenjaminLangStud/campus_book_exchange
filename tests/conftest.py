"""Shared fixtures for application tests."""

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
