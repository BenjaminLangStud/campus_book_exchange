# Campus Book Exchange

A Flask application for university students to list textbooks, browse books offered by other students, send offers to sellers, and manage listing visibility. Sellers can mark their own listings as sold.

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

Open the local address printed by Flask. Students can register, log in, browse books, list their own books with asking prices in euros (€), and send an offer message with an optional proposed price in euros. Sellers can view offers for their listings, mark their own books sold, and unlist or relist them. Other students cannot manage someone else's listings or view offers sent to another seller.

Listing owners can edit title, author, condition, and asking price or permanently delete their listings. Deleting a listing also removes offers associated with it.

The browse page supports title/author search, status and condition filters, price-range filters, sorting, and paginated results. Unlisted listings remain visible only to their owner.

Signed-in students use one **Offers** navigation link to switch between Received and Sent tabs. The account area combines Log in and Register tabs under one **Account** navigation link.

Set `CAMPUS_BOOK_EXCHANGE_SECRET_KEY` to a secure secret so signed-in sessions remain valid across restarts. If it is unset, the app generates a key for the current process.

Student usernames may contain 2–32 characters, and passwords must contain 2–128 characters. Offer messages are limited to 2,000 characters. Asking and proposed prices must be positive, no greater than €999,999.99, and use no more than two decimal places.

State-changing browser requests require a CSRF token stored in the signed session. When deploying over HTTPS, configure `SESSION_COOKIE_SECURE=True` and serve the application only over HTTPS. The default session cookie settings are HTTP-only and use `SameSite=Lax`; secure cookies remain disabled by default for local HTTP development.

## Run tests

```powershell
python -m pytest
```

Expiry tests use a controllable clock, so they do not wait in real time.

## Storage and listing expiry

Student accounts, book listings, and offers are stored in SQLite and survive application restarts. The default database is `<Flask instance_path>/campus_book_exchange.sqlite3`; integrations can override it with the Flask `DATABASE_PATH` setting passed to `create_app`. The database starts empty; data from earlier in-memory runs is not imported. Back up the database file with the application stopped. Passwords are stored as hashes, not plaintext.

When a seller marks a listing sold, it remains visible with a **Sold** label for seven days. Expired sold listings and their offers are removed when the app next receives a request; cleanup does not run while the app is idle. Unsold listings do not expire. Unlisted books are hidden from other students but remain visible to their seller. Offers are messages only; the app does not process payments.
