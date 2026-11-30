# Campus Book Exchange Implementation Plan

## Goal

Build a working Flask application for university students to list books for sale. Students can browse listings and sellers can mark their own books sold. Sold listings remain visible with a **Sold** label for seven days, then are removed automatically when the app next handles a request.

## Confirmed scope and constraints

- Use Python, Flask, and plain HTML, CSS, and JavaScript.
- Put application source files under `src/`.
- Use typed, modular Python classes with focused responsibilities; use `snake_case` for variables and `CamelCase` for classes.
- Store users and listings in memory only. Data is intentionally lost when the process restarts.
- Include basic in-memory student login/session support to enforce seller ownership.
- Do not add payment processing.
- Keep sold listings visible for seven days after they are marked sold. Clean up expired listings during incoming requests; if no request arrives at the expiry time, deletion occurs on the next request.
- Unsold listings do not expire.

## Implementation checklist

- [x] **1. Inspect the starting project and available tooling**
  - Review the existing project files and `AGENTS.MD`.
  - Check for existing source code, dependency manifests, test configuration, and application entry points before adding or changing files.
  - Preserve existing project conventions and avoid introducing persistence.

- [x] **2. Set up the Flask application structure**
  - Place the application package and all runtime source code under `src/campus_book_exchange/`, with focused `models/`, `repositories/`, `services/`, and `routes/` modules.
  - Add or update the dependency manifest only as needed for Flask and the selected test runner.
  - Create an application factory and runtime entry point so routes and in-memory services can be initialized consistently in both runtime and tests.
  - Keep templates and static assets under the application package.

- [x] **3. Implement typed in-memory domain and storage**
  - Define typed `BookListing` and `Student` models. A listing stores title, author, condition, positive asking price, seller ID, status, creation time, and optional sold time.
  - Implement in-memory book and student repositories with standard Python dictionaries/lists; do not add a database or file persistence.
  - Implement a listing service to create listings, retrieve listings, authorize owner-only sold transitions, and remove listings at least seven days past their sold time.
  - Validate that all book fields are present, that the price is positive, and that condition is non-empty; return clear validation errors.

- [x] **4. Implement basic student access and ownership checks**
  - Add in-memory student registration, login, and logout flows using a unique student username and password.
  - Store password hashes rather than plaintext passwords and keep the authenticated student ID in the Flask session.
  - Associate each new listing with the currently authenticated student.
  - Require the authenticated seller to own a listing before allowing it to be marked sold; return an appropriate error for unauthenticated or unauthorized requests.

- [x] **5. Add Flask routes and the browser interface**
  - Add routes for `/register`, `/login`, `/logout`, `/books`, `/books/new`, and `/books/<listing_id>/sold`.
  - Run expiry cleanup at the start of each request so overdue sold listings disappear on the next request.
  - Add plain HTML templates for authentication, browsing, and listing creation, plus static CSS/JavaScript under `src/campus_book_exchange/`.
  - Present the required book details, clear validation/authentication feedback, and a visible **Sold** status for sold books that have not expired.

- [x] **6. Add focused automated tests and verify behavior**
  - Add tests under `tests/` for the domain/service and Flask routes using the project's selected test runner.
  - Use a controllable clock or equivalent test seam for expiry tests; do not wait in real time.
  - Run the focused suite, fix failures caused by the implementation, then run any directly relevant existing checks.

- [x] **7. Document setup and behavior**
  - Update the README with installation, run, and test commands.
  - Explain that data and student accounts are in memory and reset on restart, and that expiry cleanup happens on incoming requests.

## Testing strategy

### Automated tests

- **Domain and validation:** Verify a valid book listing preserves title, author, condition, price, and seller identity. Verify missing required values and non-positive prices are rejected with clear errors.
- **Listing lifecycle:** Verify new listings are visible as available; marking a listing sold records its sold time and changes its status; a second sold transition does not incorrectly reset the original sold time.
- **Ownership and authentication:** Verify registration/login establishes the expected session, logout clears it, an unauthenticated user cannot create or mark listings sold, the owner can mark their own listing sold, and another student cannot.
- **Expiry boundary:** With a controllable clock, verify sold listings remain visible just before seven days, are removed at or after seven days, and unsold listings are not removed.
- **Request-triggered cleanup:** Verify an incoming request triggers removal of expired listings, while documenting that an idle app will not run cleanup until another request arrives.
- Run the focused tests with the test command established in step 2 (for example, `pytest` if pytest is selected). Run existing lint/type checks only if the project already provides them or they are added as a direct project requirement.

### Manual acceptance check

1. Start the Flask app using the documented run command.
2. Register and log in as a student, then create a listing and verify all entered book details appear in the listing view.
3. Log in as another student and verify the first student's listing cannot be marked sold by that account.
4. Log back in as the seller, mark the listing sold, and verify it remains visible with a **Sold** label.
5. Confirm the automated clock-controlled tests demonstrate removal after the seven-day threshold; do not wait seven real days during manual testing.

## Decisions and considerations

- The seven-day duration is measured from the time a listing is marked sold, not from its creation time.
- Request-triggered cleanup does not run at the exact expiry instant in an idle application; it runs when the next request arrives.
- In-memory login and listing data are suitable for this project prototype, not durable production use.
