"""Flask application construction."""

import os
import secrets
from collections.abc import Callable, Mapping
from datetime import datetime

from flask import Flask

from campus_book_exchange.routes import web
from campus_book_exchange.services import create_services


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
    services = create_services(clock=clock)
    app.extensions["campus_book_exchange"] = services

    @app.before_request
    def remove_expired_sold_listings() -> None:
        services.listing_service.remove_expired_sold_listings()

    app.register_blueprint(web)
    return app
