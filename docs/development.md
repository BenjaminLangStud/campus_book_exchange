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

The application factory is `campus_book_exchange.app.create_app`. Each app instance gets its own in-memory student, book, and offer repositories and services.

## Run tests

```powershell
python -m pytest
```

Tests use Flask's test client for route workflows. Expiry tests inject a controllable clock into `create_app(..., clock=...)`, allowing boundary checks without waiting seven days.

## Configuration and runtime behavior

Flask sessions are signed using `CAMPUS_BOOK_EXCHANGE_SECRET_KEY`. If this environment variable is unset, the app generates a random key when it starts. Configure the same secure value outside source control across processes if they need to verify the same session cookies.

Accounts, listings, and offers are stored only in process memory; they are discarded when the process exits and are not shared across worker processes. Passwords are stored as hashes. A stable session-signing key does not make application data persistent, so this application is intended for a single-process prototype rather than a durable multi-worker deployment. The request hook removes expired sold listings and their offers before route handling, so cleanup does not happen while the app is idle.

## Source layout

- `src/campus_book_exchange/models/`: typed domain models.
- `src/campus_book_exchange/repositories/`: repository contracts and in-memory implementations.
- `src/campus_book_exchange/services/`: validation, listing lifecycle, student access, offer handling, and service composition.
- `src/campus_book_exchange/routes/`: Flask browser routes.
- `src/campus_book_exchange/public/templates/`: Jinja HTML templates.
- `src/campus_book_exchange/public/static/`: CSS and JavaScript assets.
- `tests/`: service and route tests.

The `pyproject.toml` configures package discovery, frontend package data, the optional test dependency, and pytest defaults.
