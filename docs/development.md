# Development Guide

## Requirements and installation

Use Python 3.10 or newer. From the project root, create a virtual environment and install the app with its test dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
```

On other platforms, use the platform's virtual-environment activation command.

## Run the application

```powershell
python -m campus_book_exchange
```

The application factory is `campus_book_exchange.app.create_app`. Normal app instances use SQLite repositories. Set the Flask `DATABASE_PATH` configuration value to select a database file; otherwise the app uses `<Flask instance_path>/campus_book_exchange.sqlite3`. Each repository operation opens and closes its own SQLite connection. Calling `create_services()` directly without a database still creates in-memory repositories for isolated service tests.

## Run tests

```powershell
python -m pytest
```

Tests use Flask's test client for route workflows. Expiry tests inject a controllable clock into `create_app(..., clock=...)`, allowing boundary checks without waiting seven days.

## Configuration and runtime behavior

Flask sessions are signed using `CAMPUS_BOOK_EXCHANGE_SECRET_KEY`. If this environment variable is unset, the app generates a random key when it starts. Configure the same secure value outside source control across restarts and processes if existing session cookies should remain valid.

Registration allows usernames of 2–32 characters and passwords of 2–128 characters. Offer messages are limited to 2,000 characters. Monetary values are positive `Decimal` amounts with no more than two decimal places and a maximum of €999,999.99. Browser attributes mirror these limits, while services remain the authoritative validation boundary.

All POST requests require a per-session CSRF token. Templates obtain the token from the application context and include it as `_csrf_token` in hidden form fields. Missing or mismatched tokens return HTTP 400 before route-side mutations run.

The application sets session cookies to HTTP-only and `SameSite=Lax`. Secure cookies default to disabled so local HTTP development works. For HTTPS deployments, set `SESSION_COOKIE_SECURE=True` through the Flask configuration and serve the application only over HTTPS.

The account UI is combined at `/account` with `tab=login` or `tab=register`. `/login` and `/register` remain compatibility redirects, and their direct POST routes still support account actions.

The offer UI is combined at `/offers` with `tab=received` or `tab=sent`. `/offers/sent` remains a compatibility redirect to the Sent tab.

Accounts, listings, and offers are stored in SQLite and shared across app instances using the same database file. Passwords are stored as hashes. The database starts empty; prior in-memory data is not transferred. For a simple backup, stop the app before copying the database file. The request hook removes expired sold listings and their offers before route handling, so cleanup does not happen while the app is idle.

## Source layout

- `src/campus_book_exchange/models/`: typed domain models.
- `src/campus_book_exchange/repositories/`: repository contracts, in-memory and SQLite implementations, and the packaged `schema.sql`.
- `src/campus_book_exchange/services/`: validation, listing lifecycle, student access, offer handling, and service composition.
- `src/campus_book_exchange/routes/`: Flask browser routes.
- `src/campus_book_exchange/public/templates/`: Jinja HTML templates.
- `src/campus_book_exchange/public/static/`: CSS and JavaScript assets.
- `tests/`: service and route tests.

The `pyproject.toml` configures package discovery, frontend package data, the optional test dependency, and pytest defaults.
