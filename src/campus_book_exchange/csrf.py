"""CSRF protection for state-changing browser requests."""

import secrets
from collections.abc import MutableMapping
from hmac import compare_digest
from typing import Any

from flask import Request, render_template, session


CSRF_SESSION_KEY = "_csrf_token"


def ensure_csrf_token() -> str:
    """Return the current session CSRF token, creating it if needed."""
    token = session.get(CSRF_SESSION_KEY)
    if not isinstance(token, str) or not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def rotate_csrf_token(
    browser_session: MutableMapping[str, Any],
) -> str:
    """Replace the CSRF token stored in a browser session."""
    token = secrets.token_urlsafe(32)
    browser_session[CSRF_SESSION_KEY] = token
    return token


def validate_csrf_request(request: Request) -> tuple[str, int] | None:
    """Return an error response when a state-changing request lacks a valid token."""
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return None

    submitted_token = request.form.get("_csrf_token")
    session_token = session.get(CSRF_SESSION_KEY)
    if (
        not isinstance(submitted_token, str)
        or not isinstance(session_token, str)
        or not compare_digest(submitted_token, session_token)
    ):
        return (
            render_template(
                "error.html",
                message="Your session token is missing or invalid. Reload the page and try again.",
            ),
            400,
        )
    return None
