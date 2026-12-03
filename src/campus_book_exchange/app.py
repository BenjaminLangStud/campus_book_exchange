"""Flask application construction."""

import os
import secrets
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path

from flask import Flask, request

from campus_book_exchange.repositories import SQLiteDatabase
from campus_book_exchange.routes import auth, books, offers
from campus_book_exchange.routes.common import register_template_context
from campus_book_exchange.services import create_services
from campus_book_exchange.csrf import ensure_csrf_token, validate_csrf_request


def create_app(
    config: Mapping[str, object] | None = None,
    *,
    clock: Callable[[], datetime] | None = None,
) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(
        __name__,
        template_folder="public/templates",
        static_folder="public/static",
    )
    app.config["SECRET_KEY"] = (
        os.environ.get("CAMPUS_BOOK_EXCHANGE_SECRET_KEY") or secrets.token_hex(32)
    )
    if config is not None:
        app.config.update(config)
    if not app.config["SECRET_KEY"]:
        raise ValueError("Flask SECRET_KEY must be configured and non-empty.")
    if config is None or "SESSION_COOKIE_HTTPONLY" not in config:
        app.config["SESSION_COOKIE_HTTPONLY"] = True
    if config is None or "SESSION_COOKIE_SAMESITE" not in config:
        app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    if config is None or "SESSION_COOKIE_SECURE" not in config:
        app.config["SESSION_COOKIE_SECURE"] = False
    app.config.setdefault(
        "DATABASE_PATH",
        str(Path(app.instance_path) / "campus_book_exchange.sqlite3"),
    )
    database_path = app.config["DATABASE_PATH"]
    if not isinstance(database_path, (str, Path)) or not str(database_path).strip():
        raise ValueError("Flask DATABASE_PATH must be a non-empty path.")
    database = SQLiteDatabase(database_path)
    database.initialize()
    services = create_services(clock=clock, database=database)
    app.extensions["campus_book_exchange"] = services
    register_template_context(app)

    @app.context_processor
    def inject_csrf_token() -> dict[str, str]:
        return {"csrf_token": ensure_csrf_token()}

    @app.before_request
    def validate_csrf() -> object | None:
        return validate_csrf_request(request)

    @app.before_request
    def remove_expired_sold_listings() -> None:
        services.listing_service.remove_expired_sold_listings()

    app.register_blueprint(auth)
    app.register_blueprint(books)
    app.register_blueprint(offers)
    return app
