# Campus Book Exchange Implementation Plan

## Goal

Build a working Flask application for university students to list books for sale. Students can browse listings and sellers can mark their own books sold. Sold listings remain visible with a **Sold** label for seven days, then are removed automatically when the app next handles a request.

## Confirmed scope and constraints

- Use Python, Flask, and plain HTML, CSS, and JavaScript.
- Put application source files under `src/`.
- Use typed, modular Python classes with focused responsibilities; use `snake_case` for variables and `CamelCase` for classes.
- Keep the initial student, listing, and offer implementation in memory; the planned SQLite migration below replaces process-local storage.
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

## Planned feature: seller offers and unlisted books

### Goal

Let an authenticated student send an offer message to a book's seller. Sellers can review incoming offers and optionally unlist their books so they no longer appear in public browsing.

### Confirmed behavior

- Use a one-way offer workflow: the buyer sends a message and the seller views it in an inbox; replies and external email notifications are out of scope.
- An offer contains required message text and an optional proposed price.
- Require the buyer to be logged in. A student cannot send an offer to their own listing.
- Only the listing's seller can view its offers.
- Only available, publicly listed books accept new offers.
- Unlisted books disappear from other students' browse results, but remain visible and manageable to their seller. The seller can list them again.
- Offers and listing visibility are in-memory only, consistent with existing account and listing storage. Offers associated with a listing are removed when that listing is deleted.

### Implementation checklist

- [x] **8. Add offer model and in-memory storage**
  - Define a typed offer model with sender, listing, message text, optional proposed price, and creation time.
  - Add an in-memory offer repository and wire it through the application service container.
  - Remove offers associated with a listing when that listing is deleted.

- [x] **9. Add owner-controlled listing visibility**
  - Extend listing state and service operations to let only the listing owner list or unlist a book.
  - Hide unlisted books from other students' browse results while keeping them visible and manageable by their seller.

- [x] **10. Implement offer submission and seller inbox**
  - Require authentication and validate required message text and any optional proposed price.
  - Reject self-offers and offers on sold or unlisted books.
  - Restrict offer access to the listing's seller and provide an inbox view.

- [x] **11. Add the offer and visibility interface**
  - Add an offer action and submission form to eligible book listings.
  - Add seller inbox navigation and a view for received offers.
  - Add owner-only controls to list or unlist a book, using the existing frontend patterns and styles.

- [x] **12. Add focused tests and update documentation**
  - Add service and route tests for offers, listing visibility, access control, and expired-listing cleanup.
  - Update the user guide to explain offers, unlisting, and in-memory storage behavior.
  - Run the focused tests and the existing test suite.

### Frontend update plan

The frontend flow below was implemented with step 11:

1. **Offer entry point:** Show **Make an offer** on available, listed books for logged-in students other than the seller. Give signed-out visitors a login link instead.
2. **Offer form:** Open a dedicated page showing the selected book, with required message text and an optional positive proposed price. Show validation and eligibility errors explicitly.
3. **Seller inbox:** Add an **Offers** navigation link for logged-in students. Display received offer messages with sender username, book title, optional price, and timestamp. Keep the route restricted to the logged-in seller's listings.
4. **Visibility controls:** Show the seller an **Unlist book** or **List book again** action on their own listing. Display an **Unlisted** status to its owner; exclude unlisted books from everyone else's browse page.
5. **Responsive styling and verification:** Reuse the existing page, form, button, and status styles; verify the buyer-to-seller offer flow and seller-only listing visibility with route tests and a manual browser walkthrough.

### Testing strategy

#### Automated tests

- **Offer validation:** Verify valid offers preserve sender, listing, optional price, message text, and creation time. Reject missing text, invalid prices, and attempts to offer on one's own listing.
- **Offer access:** Verify offer submission requires login, only the listing owner can view offers, and hidden or sold listings cannot receive new offers.
- **Listing visibility:** Verify hidden books do not appear in another student's browse view, remain visible to their seller, and reappear publicly when relisted.
- **Offer privacy and cleanup:** Verify offer content is not visible to other students and offers are removed when an expired sold listing is deleted.

#### Manual acceptance check

1. Log in as one student and submit an offer on another student's available, listed book, including a proposed price.
2. Log in as the seller and verify the offer appears in the seller inbox but is not exposed to other students.
3. Unlist the book and verify it remains visible to its seller, is absent from other students' browse results, and cannot receive new offers.
4. Relist the book and verify it appears in public browsing and can receive new offers again.

## Planned UI/UX improvement: compact, task-focused interface

### Goal

Reduce excessive padding, oversized headings and controls, and unnecessary visual emphasis so students can scan listings and complete common tasks with less scrolling. Keep text readable, actions clear, and interactive targets accessible.

### Scope and considerations

- Refine the existing HTML and CSS without changing the app's domain behavior or adding frontend frameworks.
- Prioritize compact spacing and visual hierarchy across browsing, listing cards, forms, navigation, and offers.
- Preserve accessible focus visibility, sufficient contrast, and comfortable touch targets while reducing surrounding whitespace.
- Treat search/filter/sort and two-way buyer-seller messaging as separate feature decisions rather than silently expanding this visual refinement.
- Decide which currency to display for asking and proposed prices before adding currency labels.

### Implementation checklist

- [x] **13. Establish a compact visual scale**
  - Review current spacing, typography, button, card, and page-width rules in `src/campus_book_exchange/public/static/styles.css`.
  - Define a small, consistent set of spacing and typography values and apply them to shared page elements.
  - Reduce page-header, navigation, form-panel, card, and section padding while retaining clear grouping and readable line lengths.

- [x] **14. Tighten browse and listing-card hierarchy**
  - Reduce excess whitespace in the browse heading and book cards so more listings are visible without scrolling.
  - Make title, price, condition, availability, and seller-only badges easy to scan without competing for emphasis.
  - Keep the main action distinct; render secondary seller actions with a quieter, compact treatment.
  - Keep the signed-out offer link understated and inline rather than presenting it as a large call to action.

- [x] **15. Compact forms and offer inbox**
  - Reduce excess padding and vertical gaps in login, registration, listing, offer, and inbox pages.
  - Group field labels, controls, helper text, and validation feedback consistently.
  - Make offer cards concise while keeping sender, book title, proposed price, message, and timestamp understandable.

- [x] **16. Improve task continuity and action feedback**
  - Return signed-out users to the intended book or offer form after login.
  - Keep success and error feedback concise and close to the action that caused it.
  - Use consistent, proportionate confirmation for consequential seller actions such as marking sold or unlisting.

- [x] **17. Review information clarity**
  - Use page titles and headings that accurately describe the displayed listing states.
  - Confirm the price currency and display it consistently in listing cards, offer forms, and received offers.
  - Record any search, filter, or sort requirements separately if they are wanted for this iteration.

- [x] **18. Verify responsive behavior and accessibility**
  - Check browse, account, listing, offer, and inbox pages at narrow mobile, tablet, and desktop widths.
  - Verify there is no horizontal overflow, clipped content, or excessive vertical space at common viewport sizes.
  - Verify keyboard navigation, visible focus, readable text, color contrast, and sufficiently large interactive targets after compaction.

- [x] **19. Compare and document the refined experience**
  - Capture before-and-after views at consistent viewport sizes and review how many listings and actions fit in the initial viewport.
  - Run the full test suite and focused route tests for authentication return paths and offer/listing actions.
  - Update the user guide if interaction flows or visible labels change.

## Planned feature: SQLite persistence

### Goal

Replace process-local student, listing, and offer storage with a lightweight SQLite database while preserving the existing application behavior and repository-based design.

### Scope and proposed defaults

- Use Python's built-in `sqlite3` module; do not add an ORM or a runtime dependency.
- Keep the repository protocols and in-memory repositories available for isolated service tests.
- Use SQLite implementations for normal application startup, with `DATABASE_PATH` as the Flask configuration key.
- Default the database to `<Flask instance_path>/campus_book_exchange.sqlite3`, outside the source package; ignore SQLite database and sidecar files in Git.
- Preserve existing validation, username case-insensitivity, authentication, listing ownership and visibility, offer privacy/read state, and seven-day sold-listing expiry behavior.
- Start with an empty database; do not add an export/import facility for the existing in-memory data.

### Implementation checklist

- [x] **20. Confirm database configuration and data cutover**
  - Use `DATABASE_PATH` as the Flask configuration key and `<Flask instance_path>/campus_book_exchange.sqlite3` as the default database path.
  - Start with an empty database; existing in-memory data will not be exported or imported.
  - Ignore SQLite database and sidecar files in Git.

- [x] **21. Implement the SQLite schema and repositories**
  - Add a small database initialization component that creates the students, listings, and offers tables idempotently.
  - Add SQLite implementations of the existing student, book listing, and offer repository contracts.
  - Enforce unique student IDs and case-insensitive usernames, and use foreign keys so offers are removed when their listing is deleted.
  - Store monetary `Decimal` values without converting them to floating point, and serialize/restore timestamps consistently as timezone-aware UTC values.
  - Use explicit transactions for writes and ensure SQLite foreign-key enforcement is enabled for every connection.

- [x] **22. Wire SQLite into application startup**
  - Update service composition and the Flask application factory to initialize SQLite repositories using the configured database path.
  - Keep services and routes dependent on repository contracts rather than SQLite-specific details.
  - Use isolated temporary database files in tests so separate app instances do not share test state.

- [x] **23. Preserve behavior and handle database lifecycle**
  - Keep request-triggered cleanup of sold listings at the existing seven-day boundary, including associated offer deletion.
  - Ensure repository operations close or release connections reliably and do not share an unsafe global connection across requests.
  - Surface database initialization and operation failures rather than silently falling back to in-memory storage.

- [x] **24. Add focused repository and persistence tests**
  - Verify students, listings, and offers can be stored, retrieved, and reconstructed with their domain values intact.
  - Verify username uniqueness remains case-insensitive, offer read state persists, and deleting a listing removes its offers.
  - Verify repository writes roll back cleanly when an operation fails.
  - Keep existing in-memory repository and service tests to protect current behavior.

- [x] **25. Verify app-level persistence and existing workflows**
  - Create data through the application, create a second app instance against the same temporary database, and verify accounts, listings, and offers remain available.
  - Run existing route and service tests for authentication, ownership, visibility, offer access, and expiry against the configured repository setup.
  - Run the full test suite after the focused checks pass.

- [x] **26. Update setup and storage documentation**
  - Document the default database location, how to configure another path, and that data now survives application restarts.
  - Explain that a stable Flask secret key is still needed for sessions to remain usable across restarts.
  - Document basic backup expectations and clarify that pre-existing in-memory data is not transferred.
