# Campus Book Exchange Documentation

Campus Book Exchange is a Flask application for students to list and browse second-hand books, send offers to sellers, and manage listing visibility. Sellers can mark their own listings as sold. The app uses in-memory storage and does not process payments.

## Documentation

- [Student usage guide](./user-guide.md): account setup, browsing, listing a book, sending offers, managing visibility, and marking it sold.
- [Development guide](./development.md): environment setup, running the app, tests, configuration, and project structure.

For the short setup instructions, see the [project README](../README.md).

## Application structure

The Python application is in `src/campus_book_exchange/`:

- `models/` defines students, books, offers, and listing status.
- `repositories/` provides in-memory storage.
- `services/` validates input and implements account, listing, visibility, and offer behavior.
- `routes/` connects browser requests to the services.
- `public/templates/` contains the HTML pages.
- `public/static/` contains CSS and JavaScript.

`create_app()` constructs a Flask app and a fresh set of in-memory services. Before each request, the app removes sold listings whose seven-day retention period has elapsed, along with their offers. This cleanup only runs when a request arrives.

## Routes

| Route | Methods | Purpose |
| --- | --- | --- |
| `/` | GET | Redirect to the book listings |
| `/register` | GET, POST | Show registration form and create an account |
| `/login` | GET, POST | Show login form and start a student session |
| `/logout` | POST | End the current student session |
| `/books` | GET | Browse available and not-yet-expired sold listings |
| `/books/new` | GET, POST | Show the listing form and create a book listing |
| `/books/<listing_id>/sold` | POST | Mark a listing sold if the current student owns it |
| `/books/<listing_id>/offer` | GET, POST | Show the offer form and submit an offer on an available listed book |
| `/offers` | GET | Show offers received for the current student's listings |
| `/books/<listing_id>/visibility` | POST | List or unlist a book if the current student owns it |

The browser UI is the supported interface; there is no separate JSON API.
