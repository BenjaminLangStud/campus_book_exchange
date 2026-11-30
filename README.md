# Campus Book Exchange

A Flask application for university students to list textbooks and browse books offered by other students. Sellers can mark their own listings as sold.

## Project layout

- Python application code lives in `src/campus_book_exchange/`.
- Frontend templates and static assets are grouped separately under `src/campus_book_exchange/public/`.
- Additional project and usage documentation is available in [`docs/`](./docs/README.md).

## Requirements

- Python 3.10 or newer
- Windows PowerShell examples are shown below; use the corresponding `python` and activation commands on other platforms.

## Set up the environment

From the project root, create and activate a virtual environment, then install the application and its test dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
```

## Run the application

```powershell
python -m campus_book_exchange
```

Open the local address printed by Flask. Students can register an account, log in, browse the listings, and add books with a title, author, condition, and asking price. A seller can mark their own available listing sold; other students cannot.

Set `CAMPUS_BOOK_EXCHANGE_SECRET_KEY` to a secure secret when a stable session-signing key is needed; if it is unset, the app generates a key for the current process. A stable key does not make accounts or listings persistent: all application data is process-local and is lost on restart.

## Run tests

```powershell
python -m pytest
```

Expiry tests use a controllable clock, so they do not wait in real time.

## Storage and listing expiry

Student accounts and book listings are held in memory only. They are lost when the application process restarts; this project does not use a database or other persistence. Passwords are stored as hashes, not plaintext.

When a seller marks a listing sold, it remains visible with a **Sold** label for seven days. Expired sold listings are removed when the app next receives a request; cleanup does not run while the app is idle. Unsold listings do not expire. Marking a book sold records the seller's action and does not process payments.
