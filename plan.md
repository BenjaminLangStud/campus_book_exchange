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

## Planned hardening and feature expansion

### Goal

Improve the application's security, validation, data integrity, and core marketplace workflows in the following implementation order:

1. CSRF protection and secure session configuration
2. Account and input validation limits
3. Atomic offer/listing operations
4. Listing editing and deletion
5. Search, filtering, sorting, and pagination
6. Complete offer lifecycle and buyer inbox

Keep the existing Flask, plain HTML/CSS/JavaScript, repository contracts, SQLite, service, and test conventions throughout these changes. Do not add payments, real-time chat, or external messaging services as part of this roadmap.

## Implementation checklist

### 27. Add CSRF protection and secure session configuration

**Goal:** Make every state-changing browser action resistant to cross-site request forgery and ensure sessions use safe defaults.

- [x] **27.1. Install and configure CSRF protection**
  - Add a CSRF dependency or use a small repository-owned implementation consistent with Flask.
  - Generate a per-session CSRF token and expose it to templates.
  - Add the hidden CSRF field to every POST form, including logout, registration, login, listing creation, offer submission, marking sold, and visibility changes.
  - Reject missing or invalid tokens before route-side mutations occur.
  - Exempt no application POST route unless a separately tested JSON/API design explicitly requires it.

- [x] **27.2. Add secure session and cookie settings**
  - Keep a stable Flask secret key requirement for deployed and multi-process use.
  - Configure `SESSION_COOKIE_HTTPONLY = True` and `SESSION_COOKIE_SAMESITE = "Lax"`.
  - Configure `SESSION_COOKIE_SECURE = True` for HTTPS deployments.
  - Keep a clear local-development HTTP exception documented separately from production defaults.
  - Add a short session lifetime or refresh policy if deployment behavior requires one.

- [x] **27.3. Protect and test state-changing routes**
  - Reject cross-site POST requests and verify that valid CSRF tokens are accepted.
  - Verify logout, sold, visibility, listing creation, registration, login, and offer routes all contain and validate CSRF tokens.
  - Preserve safe redirect handling and ensure CSRF failures do not sign the student out or mutate data.
  - Continue to enforce ownership and offer eligibility independently of CSRF checks.

- [x] **27.4. Document deployment behavior**
  - Update the README and development guide with the secure cookie requirements for HTTPS.
  - Explain that a stable `CAMPUS_BOOK_EXCHANGE_SECRET_KEY` is required across application restarts and processes.
  - Document local-development behavior for `SESSION_COOKIE_SECURE`.

**Testing strategy**

- Test missing, malformed, reused, and valid CSRF tokens.
- Test every POST route without a token and with a token from another student/session.
- Test that invalid CSRF submissions create no student, listing, offer, status, or visibility changes.
- Test session cookies for HTTP-only, same-site, and secure settings in development and production-like configuration.
- Run the complete existing test suite after template and route changes.

### 28. Strengthen account and input validation

**Goal:** Establish consistent, documented limits for account fields, listing fields, offer fields, and monetary values.

- [x] **28.1. Define account constraints**
  - Add reasonable username minimum and maximum lengths in `StudentAccessService`.
  - Add a minimum and maximum password length without imposing an unnecessary character-class requirement.
  - Normalize usernames consistently for case-insensitive uniqueness while preserving their display form.
  - Define clear validation errors for whitespace-only, too-long, or malformed account fields.

- [x] **28.2. Limit listing and offer text**
  - Keep existing title, author, and condition limits and expose them consistently in templates and service validation.
  - Add a maximum offer-message length, for example 2,000 characters, and document it in the offer form.
  - Add a maximum proposed-price limit consistent with the listing's asking-price limit.
  - Optionally add maximum sender, listing, and identifier lengths at repository boundaries.

- [x] **28.3. Normalize monetary values**
  - Parse asking and proposed prices as `Decimal`, not floating-point values.
  - Reject values with more than two decimal places rather than silently rounding them.
  - Normalize accepted values to a fixed two-decimal representation.
  - Preserve a positive lower bound and the existing `€999,999.99` asking-price ceiling.
  - Decide whether a proposed price may exceed the asking price and display the result consistently; the initial implementation should allow it unless a rule is explicitly added.

- [x] **28.4. Add browser and service validation**
  - Match `maxlength`, `min`, `max`, and `step` attributes to server-side limits.
  - Retain submitted valid fields after validation errors and avoid echoing passwords.
  - Return concise field or form errors close to the submitting action.
  - Do not rely on browser validation because malicious or modified requests must still be rejected.

- [x] **28.5. Improve password storage safely**
  - Retain Werkzeug password hashes and migrate legacy hashes only if a supported scheme upgrade is later needed.
  - Consider login throttling or a persistent failed-login mechanism after abuse scenarios are defined.
  - Avoid storing usernames or passwords in logs, flash messages, or exception details.

**Testing strategy**

- Test username boundaries, case-insensitive duplicates, Unicode normalization, and whitespace.
- Test password boundaries and verify plaintext passwords are never returned or stored.
- Test two-decimal, zero, negative, infinite, excessive, and over-length monetary values.
- Test offer-message and listing-text boundaries in both service and route tests.
- Verify browser and server limits agree and failed submissions leave no partial database writes.

### 29. Make offer and listing transitions atomic

**Goal:** Prevent concurrent operations from offering on unavailable listings or changing listing state inconsistently.

- [x] **29.1. Add repository-level offer transactions**
  - Add an atomic offer creation operation that verifies the listing exists, is owned by another student, is available, and is listed.
  - Perform the listing lookup and offer insert in one explicit database transaction.
  - Map repository-level transaction conflicts to existing `ListingNotFoundError`, `OfferSelfSubmissionError`, or `OfferListingUnavailableError` domain errors.
  - Keep the in-memory repository implementation behaviorally equivalent for isolated service tests.

- [x] **29.2. Add atomic listing transitions**
  - Add repository operations or conditional updates for marking a listing sold and changing visibility.
  - Prevent a sold listing from being marked sold again without relying only on a prior read.
  - Prevent contradictory visibility transitions where the listing state is changed by another process.
  - Retain the listing-owner checks in services and enforce them in repository operations where appropriate.

- [x] **29.3. Make offer and listing cleanup consistent**
  - Keep expiry cleanup and associated offer deletion in a transaction.
  - Ensure a listing is not deleted if its offers cannot be removed because of a database failure.
  - Use foreign-key cascading as an additional safeguard for offer deletion.
  - Continue to run cleanup at the start of incoming requests while documenting that an idle app does not schedule expiry work.

- [x] **29.4. Harden SQLite concurrent access**
  - Configure a SQLite busy timeout for short lock contention.
  - Add WAL mode or a documented alternative if concurrent write testing requires it.
  - Define a retry policy only for transient lock failures, not for validation or ownership errors.
  - Surface persistent database failures instead of silently falling back to in-memory storage.

**Testing strategy**

- Test offer creation against an available, sold, unlisted, missing, and self-owned listing.
- Use threaded or synchronized test calls to prove that concurrent sold and offer operations produce exactly one valid outcome.
- Test concurrent visibility changes and repeated sold transitions.
- Test expiry cleanup together with offer deletion and transaction rollback.
- Run repository rollback tests for inserted offer and listing updates.

### 30. Add listing editing and deletion

**Goal:** Let sellers correct or remove listings they own while keeping public and offer behavior consistent.

- [x] **30.1. Extend repository and service contracts**
  - Add methods to retrieve and update editable listing fields.
  - Add an owner-only edit operation for title, author, condition, and asking price.
  - Add an owner-only permanent deletion operation.
  - Keep editing and deletion behavior separate from mark-as-sold and visibility operations.

- [x] **30.2. Define lifecycle rules**
  - Allow editing available and sold listings retained in the current seven-day period.
  - Decide whether editing a sold listing changes public status or only its book details; preserve the Sold label in the initial implementation.
  - Allow sellers to permanently delete available, sold, or unlisted listings.
  - Delete associated offers when a listing is permanently deleted.

- [x] **30.3. Add the editing interface**
  - Add an owner-only `/books/<listing_id>/edit` GET/POST route.
  - Pre-populate the existing listing form and preserve validation feedback.
  - Add a clearly labeled edit action next to existing seller controls.
  - Add a delete POST action with a destructive-action confirmation.
  - Redirect deleted or edited listings appropriately and avoid exposing stale offer links.

- [x] **30.4. Update public and seller views**
  - Show edited details consistently on browse cards and offer pages.
  - Remove deleted listings from public browse and seller views immediately.
  - Add success and error feedback for edit and delete actions.
  - Keep offer privacy, ownership checks, and sold-status rules unchanged.

**Testing strategy**

- Test owner and non-owner edit/delete routes for available, sold, and unlisted listings.
- Test unauthenticated edit/delete redirects and unauthorized 403 responses.
- Test invalid edits preserve the original database record.
- Test deletion removes the listing and cascading offers.
- Test navigation to an edited or deleted listing and verify missing listings return 404 responses.

### 31. Add search, filtering, sorting, and pagination

**Goal:** Make the growing marketplace easy to browse without loading every listing into template code.

- [x] **31.1. Define browse query behavior**
  - Search case-insensitively across title and author.
  - Filter available, sold, or all state as a clear public-browse option.
  - Filter by condition and optionally an exact or range-based price.
  - Keep unlisted books visible only to their owners.
  - Preserve sold-listing expiry behavior and remove expired records during request cleanup.

- [x] **31.2. Add repository query support**
  - Extend `BookListingRepository` with a paginated and filtered query method.
  - Add database indexes for title, author, status, is_listed, seller_id, created_at, and sold_at where useful.
  - Return a typed page containing listing rows and total count.
  - Keep in-memory repository behavior and result ordering equivalent for test consistency.

- [x] **31.3. Add sorting and pagination**
  - Support sorting by newest, lowest price, highest price, and title.
  - Use a bounded page size, for example 20 listings per page.
  - Use stable ordering and include listing ID as a tie-breaker.
  - Add previous, next, and page-number navigation only when appropriate.

- [x] **31.4. Build the browse interface**
  - Add a compact search field and filter/sort form above the listing grid.
  - Preserve active query parameters and current page across form submission and pagination.
  - Reuse flash and validation patterns for invalid filter values.
  - Avoid filtering with unbounded free-form SQL or interpolated query fragments.

- [x] **31.5. Define empty states**
  - Distinguish no listings in the database from no listings matching current filters.
  - Provide a clear reset-filters action.
  - Keep seller-owned unlisted listings available in their own browse view.

**Testing strategy**

- Test title/author search, condition/status filtering, price bounds, sorting, and page boundaries.
- Test that unlisted listings are excluded from other viewers and included for their owner.
- Test expired sold listings are absent and unsold listings remain.
- Test invalid sort/filter/page parameters fail safely or fall back to documented defaults.
- Test query limits and verify repository methods do not load the full database into memory for one page.

### 32. Complete the offer lifecycle and buyer inbox

**Goal:** Provide an understandable offer state for both buyers and sellers while keeping offer content private.

- [x] **32.1. Extend the offer domain model**
  - Add an explicit offer status such as pending, accepted, declined, withdrawn, or cancelled.
  - Persist status changes and timestamps for status updates.
  - Decide whether a buyer may withdraw a pending offer and implement it as an owner-only action.
  - Decide whether accepting one offer automatically declines other pending offers; the initial implementation should leave this explicit and testable.

- [x] **32.2. Add seller offer actions**
  - Add owner-only accept, decline, and optionally counter actions.
  - Preserve listing ownership and offer/listing association checks.
  - Prevent status changes on expired or deleted listings.
  - Prevent accepting an offer when the listing is already sold or unlisted.
  - On accepted offer state, mark the listing sold with one explicit timestamp and preserve the existing expiry lifecycle.

- [x] **32.3. Add a buyer inbox**
  - Add a route or tab showing offers sent by the authenticated buyer.
  - Display listing title, proposed price, message, status, and timestamps.
  - Allow a buyer to view their own sent offers but not other buyers' offers.
  - Add a buyer-only withdraw action for pending offers.

- [x] **32.4. Improve seller inbox behavior**
  - Display pending, accepted, declined, and withdrawn offers with clear status labels.
  - Keep the unread count limited to unread incoming offers.
  - Separate read state from offer lifecycle status.
  - Mark only the offers visible to the seller as read.

- [x] **32.5. Define privacy and cleanup behavior**
  - Keep offer details visible only to the sender and listing owner.
  - Remove offers permanently when their listing is deleted or expires.
  - Avoid exposing offer IDs or listing state through public browse routes.
  - Do not send email or payment notifications; record only in-app state.

- [x] **32.6. Update UI and documentation**
  - Add buyer/seller offer navigation and status labels to the compact interface.
  - Provide clear confirmation for accept, decline, withdraw, and consequential listing changes.
  - Update the user guide with the offer lifecycle and explain that this remains a message/coordination workflow, not payment processing.

**Testing strategy**

- Test every valid offer-state transition and reject invalid state transitions.
- Test buyer and seller authorization for view and mutation routes.
- Test accepting an offer marks the listing sold exactly once.
- Test withdrawn offers remain private and cannot later be accepted.
- Test concurrent accepted, declined, withdrawn, and sold operations.
- Test offer privacy, inbox unread counts, read state, deletion cascade, and expiry cleanup.
- Run route, service, in-memory repository, and SQLite repository suites together.

## Cross-cutting testing and verification

- [ ] Add CSRF, validation, transaction, and feature tests to the existing test suite.
- [ ] Keep existing in-memory repositories to protect service behavior independently of SQLite.
- [ ] Use isolated temporary SQLite files for every app and repository test.
- [ ] Add coverage reporting and a single documented verification command.
- [ ] Add CI to run the full test suite on each push and pull request.
- [ ] Consider lightweight lint/type tooling only after the first six roadmap steps are complete.
- [ ] Update README and user/development documentation whenever routes or setup behavior change.

## Manual acceptance check

1. Confirm no POST action succeeds without a valid CSRF token.
2. Confirm account, listing, and offer fields reject whitespace-only, excessive-length, and invalid monetary values.
3. Open two sessions and verify simultaneous offer/sold operations produce consistent state.
4. Edit and delete a listing as its owner, then verify another student cannot change or view deleted listings.
5. Search and filter listings, change sort order, and navigate pages with active query parameters preserved.
6. Submit an offer as a buyer, view it in the buyer and seller inboxes, and verify status changes are authorized and persistent.
7. Accept an offer and verify the listing becomes sold and remains visible only for the existing seven-day retention period.
8. Withdraw or decline offers and verify invalid follow-up transitions are rejected.
9. Restart the app against the same SQLite database and verify accounts, listings, and offer states remain available.

## Planned UX improvement: unlisted books and permanent deletion

### Goal

Make unlisting and permanent deletion predictable for sellers and students who already have an active offer, while protecting offer privacy and preventing accidental data loss.

### Behavior and dependencies

- Treat an **open offer** as an offer in the pending state introduced by planned step 32. A resolved offer is accepted, declined, or withdrawn.
- An unlisted book remains visible to its seller and to students who sent a pending offer for it. It is hidden from every other student, including students who do not have an offer.
- Students who can see an unlisted book because of a pending offer may view its listing details and their own offer context, but cannot submit another offer while the book is unlisted. They must never see another student's offer.
- If an offer is resolved while the book remains unlisted, the former offer sender no longer has the pending-offer visibility exception. The seller continues to see and manage the book.
- A seller cannot permanently delete a listing while it has any pending offers. The seller must resolve every pending offer first; accepting or declining an offer follows the offer lifecycle rules in step 32.
- Once no pending offers remain, the seller may permanently delete their own listing. Deletion requires an explicit confirmation and removes all associated offers, including resolved offers, according to the existing deletion/cascade behavior.
- These rules refine the deletion permissions in step 30: deletion is not allowed for a listing with pending offers, regardless of whether it is listed, unlisted, available, or sold.
- Implement offer-status and access rules alongside step 32, and listing deletion alongside step 30. Keep authorization and eligibility enforcement in services/repositories; the interface is not the security boundary.

### Implementation checklist

- [x] **33.1. Preserve access for students with pending offers**
  - Extend the listing visibility query/service to include an unlisted listing for its seller or a student who has a pending offer on it.
  - Apply the same visibility rule to direct listing/offer-context routes so an unlisted book cannot be hidden on browse but exposed inconsistently through another URL.
  - Keep all other students from seeing the listing, and keep each offer's message and status private to its sender and the listing's seller.
  - Keep new offer submission disabled and rejected by the service for unlisted books, including for students who already have a pending offer.
  - Remove the visibility exception as soon as the student's offer is no longer pending.

- [x] **33.2. Block deletion until pending offers are resolved**
  - Add a service-level deletion guard that checks for pending offers before removing a listing.
  - Return a clear conflict/error result when pending offers remain; do not partially delete the listing or any offers.
  - Show sellers how many pending offers need resolution and link them to the relevant seller offer view.
  - Recheck the pending-offer condition atomically with deletion so concurrent offer-state changes cannot bypass the rule.
  - Preserve owner-only deletion and existing cascading cleanup of all offers after deletion becomes eligible.

- [x] **33.3. Add a deliberate permanent-delete confirmation**
  - Add a clearly labeled destructive delete action to the seller's listing controls, separate from unlisting and marking sold.
  - Require a confirmation step that identifies the book and explains that deletion is permanent and removes its offer history.
  - Do not offer a delete submission while pending offers exist; show the blocking reason and route the seller to resolve them instead.
  - Use a CSRF-protected POST for the final deletion; never mutate listing state on a GET or rely on JavaScript confirmation alone.
  - After deletion, return the seller to the listings view with clear success feedback; preserve explicit errors for missing or unauthorized listings.

- [x] **33.4. Verify visibility, deletion, and recovery paths**
  - Add service, repository, and route tests for seller visibility, pending-offer sender visibility, and exclusion of all other students.
  - Verify offer senders lose the listing visibility exception after their offer is resolved, while sellers retain access.
  - Verify unlisted books remain unavailable for new offers, including from students with an existing pending offer.
  - Verify deletion is rejected without changing the listing or any offer while at least one pending offer exists.
  - Verify deletion succeeds after all pending offers are resolved, removes the listing and associated offers, and cannot be triggered by a non-owner or invalid-CSRF request.
  - Verify the confirmation and blocked-delete states are understandable and usable with keyboard and narrow/mobile layouts.

### Manual acceptance check

1. As a seller, unlist a book that has a pending offer. Confirm the seller and that offer's sender can still see the book, while another student cannot.
2. As the offer sender, confirm the unlisted book does not accept a new offer and that no other student's offer details are visible.
3. Resolve the pending offer and confirm its sender no longer sees the unlisted book; confirm the seller still does.
4. Attempt to delete a book with pending offers and confirm deletion is blocked with a clear path to the seller offer view.
5. Resolve all pending offers, start deletion, cancel the confirmation and verify the book remains; confirm permanent deletion and verify the listing and its offer history are removed.

## Planned UI: combined offers and account access

### Goal

Reduce duplicate navigation by presenting received and sent offers on one tab-style Offers page, and combine login and registration into one signed-out Account entry point.

Preserve existing routes and behavior through compatibility redirects or aliases where they are part of tests, bookmarks, or documented URLs. Keep each offer inbox and authentication action privacy-safe and CSRF-protected.

### UX decisions

- Use a single signed-in **Offers** navigation link instead of separate **Offers** and **Sent offers** links.
- The Offers link opens `/offers` with two accessible tabs:
  - **Received**
  - **Sent**
- The URL should identify the selected tab while keeping `/offers` as the canonical page.
  - Recommended default: `/offers?tab=received`
  - Sent tab: `/offers?tab=sent`
- Tab switching should preserve browser back/forward behavior and work without JavaScript.
- Use server-rendered tab URLs and shared template markup rather than hiding one complete inbox in JavaScript.
- Use a single signed-out **Account** navigation link instead of separate **Log in** and **Register** links.
- The Account entry point opens `/account` with two accessible tabs:
  - **Log in**
  - **Register**
- Recommended URL parameters:
  - `/account?tab=login`
  - `/account?tab=register`
- If a request contains no tab, default to Log in.
- Keep `/login` and `/register` working as compatibility routes that redirect to the matching `/account` tab.
- If a signed-out student follows an offer link requiring login, successful login should return to the intended safe target and should not leave the account tabs ambiguous.
- Do not alter the current separate login/register form fields or validation limits; combine only their presentation and navigation.

### 34.1. Consolidate the signed-in Offers navigation

**Implemented:** the navigation now contains one Offers entry for both inbox views.

- [x] Replace the separate received-offer and sent-offer navigation links with one **Offers** link.
- [x] Link the new Offers entry to `/offers`.
- [x] Keep the unread received-offer count beside the Offers link.
- [x] Mark the Offers link active for both received and sent tab selections.
- [x] Remove **Sent offers** from the primary navigation.
- [x] Retain existing route names for accept, decline, and withdraw operations.

### 34.2. Create the tab-style Offers page

**Implemented:** `/offers` supports Received and Sent server-rendered tabs.

- [x] Extend `/offers` to accept `tab=received` or `tab=sent`.
- [x] Default `/offers` to the Received tab.
- [x] Reject unknown tab values safely with a default to Received and concise feedback if appropriate.
- [x] Render Received and Sent links as accessible tabs with `aria-controls`, `aria-selected`, `role="tab"`, and matching tab panels.
- [x] For Received, preserve seller inbox data, unread handling, offer statuses, accept actions, and decline actions.
- [x] Opening `/offers?tab=received` should continue to mark received offers read.
- [x] Sent-tab visits must not mark received offers read or expose received-offer data.
- [x] For Sent, render only offers sent by the authenticated student and preserve withdraw actions.
- [x] Add buyer/seller empty states specific to the selected tab.
- [x] Keep both actions and offer cards keyboard accessible and mobile responsive.

### 34.3. Consolidate and retain offer routes

**Implemented:** the combined Offers route and compatibility redirects preserve existing actions.

- [x] Add a combined `offers_page()` route or refactor the existing received/sent route handlers into shared private helpers.
- [x] Keep `received_offers()` available as a compatibility redirect to `/offers?tab=received`.
- [x] Keep `sent_offers()` available as a compatibility redirect to `/offers?tab=sent`.
- [x] Update accepted, declined, and withdrawn action redirects to return to the relevant tab.
- [x] Accepted or declined offers should return to `/offers?tab=received`.
- [x] Withdrawn offers should return to `/offers?tab=sent`.
- [x] Preserve CSRF validation and all existing ownership/status checks.
- [x] Do not expose another student's received or sent offer data in either tab.

### 34.4. Combine Login and Register into one Account entry

**Implemented:** `/account` provides combined Login/Register tabs and `/login` and `/register` remain direct compatibility paths.

- [x] Replace separate **Log in** and **Register** navigation links with one **Account** link for signed-out users.
- [x] Link the Account entry to `/account?tab=login`.
- [x] Add `/account` with `tab=login` or `tab=register`.
- [x] Default `/account` to the Login tab.
- [x] Render login and registration as accessible server-rendered tabs.
- [x] Preserve separate username, password, submit action, validation feedback, and CSRF fields within each tab.
- [x] Keep login and registration form submission routes isolated by POST action while sharing the account tab page.
- [x] Keep `/login` and `/register` as compatibility routes.
- [x] `/login` should redirect to `/account?tab=login`.
- [x] `/register` should redirect to `/account?tab=register`.
- [x] Direct POSTs to `/login` and `/register` must remain supported and maintain their existing response behavior.
- [x] Mark the Account link active on `/account`, `/login`, and `/register`.

### 34.5. Preserve authentication redirects

**Implemented:** Account tab links and direct login/register routes retain safe `next` handling.

- [x] Move the existing safe `next` redirect logic to the combined Account page.
- [x] Login links for signed-out offers should open `/account?tab=login&next=<safe-target>`.
- [x] Registration links from signed-out offers should open `/account?tab=register&next=<safe-target>` when registration is the selected action.
- [x] Preserve safe-target validation and reject external, scheme-relative, backslash, control-character, and unsupported targets.
- [x] After successful login or registration, direct the user according to the existing safe behavior.
- [x] Successful registration should continue to show its login prompt in the Login tab.
- [x] Do not place secrets or credentials in redirect URLs.

### 34.6. Update templates and CSS

**Implemented:** shared tab markup and responsive tab styling are available.

- [x] Replace the two separate account navigation links with one **Account** link.
- [x] Update [base.html](/E:/Studium%20Repos/campus_book_exchange/src/campus_book_exchange/public/templates/base.html) for the single Offers and Account navigation entries.
- [x] Merge [offers.html](/E:/Studium%20Repos/campus_book_exchange/public/templates/offers.html) and [sent_offers.html](/E:/Studium%20Repos/campus_book_exchange/public/templates/sent_offers.html) only if the existing route structure makes a shared template clearer; keep SRP and template complexity manageable.
- [x] Keep or add dedicated account and offers tab partials rather than duplicating large action/card markup unnecessarily.
- [x] Add focused tab CSS for active, inactive, hover, and focus-visible states.
- [x] Preserve compact spacing and a 44px minimum interactive target.
- [x] Stack tabs and actions correctly on narrow viewports.
- [x] Keep the received-unread badge and status labels readable at mobile widths.
- [x] Preserve existing confirmation dialogs and CSRF hidden fields.

### 34.7. Update tests

**Implemented:** route tests cover combined navigation, tab pages, compatibility redirects, and existing POST behavior.

- [x] Update route tests that currently expect separate login/register and offers/sent-offers navigation links.
- [x] Test `/offers` defaults to Received and `/offers?tab=sent` displays only sent offers.
- [x] Test unknown or malformed `tab` values fall back safely to Received.
- [x] Test `/offers?tab=received` marks received offers read and `/offers?tab=sent` does not.
- [x] Test navigation contains one Offers link and no separate Sent offers link.
- [x] Test `/account` defaults to Login and `/account?tab=register` renders registration.
- [x] Test `/login` and `/register` compatibility redirects.
- [x] Test direct POST behavior for `/login` and `/register`.
- [x] Test the Account link replaces separate login/register links.
- [x] Test safe `next` targets through the combined account page.
- [x] Test accept/decline return to Received and withdraw returns to Sent.
- [x] Test CSRF remains required for every tab action.
- [x] Test narrow layout and accessible tab attributes at the template level.

### 34.8. Update documentation

**Implemented:** README, user guide, development guide, and plan describe the combined UI.

- [x] Update the README navigation description.
- [x] Update the user guide to explain one Offers link with Received/Sent tabs.
- [x] Update the user guide to explain one Account entry with Login/Register tabs.
- [x] Document compatibility routes `/login`, `/register`, `/offers`, `/offers/sent`, and tab query parameters.
- [x] Update development documentation for the combined route structure.
- [x] Update acceptance/manual testing instructions for tab navigation and unread behavior.

## Manual acceptance check

1. Sign out and confirm the navigation shows one **Account** link rather than separate Login and Register links.
2. Open Account and confirm the Login tab is selected by default.
3. Select Register, create an account, and confirm registration remains usable with validation and CSRF protection.
4. Open Account directly through a login link and confirm the Login/Register tabs retain a valid safe `next` target.
5. Sign in and confirm the navigation shows one **Offers** link, one unread badge, no separate Sent offers link, and existing browser actions remain available.
6. Open Offers and confirm Received is selected by default.
7. Accept or decline a received offer and confirm the page remains or returns to the Received tab.
8. Select Sent and confirm only offers sent by the current student are shown.
9. Withdraw a sent offer and confirm the page remains or returns to the Sent tab.
10. Visit `/offers/sent`, `/login`, and `/register` and confirm compatibility behavior remains clear and predictable.
11. Verify tabs, action buttons, and navigation remain keyboard accessible and usable at desktop and narrow/mobile widths.

## Completed maintenance: modularize Flask routes into feature blueprints

### Goal

Split the former `routes/web.py` module into focused Flask blueprints for account access, book listings, and offers. Existing browser behavior and public URL paths are preserved.

### Current state

- `create_app()` constructs the SQLite-backed services and registers one `web` blueprint.
- `routes/web.py` contains account, browsing, listing-management, and offer workflows, plus shared authentication helpers and a template context processor.
- Templates and route handlers use `web.*` endpoint names throughout.
- CSRF validation and expired-sold-listing cleanup are application-wide `before_request` hooks in `app.py`.

### Resulting structure and route ownership

- `routes/auth.py` — account page, registration, login, and logout: `/account`, `/register`, `/login`, `/logout`.
- `routes/books.py` — home redirect, book browsing, listing creation/editing/deletion, sold status, and visibility changes: `/`, `/books`, `/books/new`, `/books/<listing_id>/edit`, `/books/<listing_id>/delete` (GET and POST), `/books/<listing_id>/sold`, `/books/<listing_id>/visibility`.
- `routes/offers.py` — offer submission and management: `/books/<listing_id>/offer`, `/offers`, `/offers/sent`, `/offers/<offer_id>/accept`, `/offers/<offer_id>/decline`, `/offers/<offer_id>/withdraw`.
- `routes/common.py` — only shared route helpers, such as typed service access and current/required student lookup. Keep safe redirect validation with the account flow unless another route needs it.
- `routes/__init__.py` — export the three blueprints for registration by the application factory.

Use descriptive blueprint names such as `auth`, `books`, and `offers`. Do not add URL prefixes or change existing paths. Keep the `/offers/sent` compatibility redirect.

### Completed implementation

- [x] Extract typed shared route helpers for service access and current/required student lookup without cross-importing feature blueprints.
- [x] Move account, book, and offer handlers into their respective feature modules while preserving paths, methods, validation, authorization, statuses, flash messages, and redirects.
- [x] Register all three blueprints in `create_app()` and register shared template context application-wide.
- [x] Keep CSRF validation and expired-listing cleanup as application-wide request hooks.
- [x] Update internal endpoint references, templates, forms, and navigation state checks to the new blueprint names.
- [x] Remove the monolithic route module after moving all handlers.

### Verification

- [x] Route integration tests pass, including a focused check that routes are assigned to the feature blueprints.
- [x] The full suite passes (`84 passed`).
- [x] Existing paths, methods, template rendering, navigation states, CSRF protection, expiry cleanup, authorization, status codes, and redirects are covered by route tests.
- [x] Review the diff for scope and whitespace errors.

### Out of scope

- Changing URL paths, route behavior, services, repositories, database schema, or frontend design.
- Introducing API blueprints, route-prefix versioning, additional dependencies, or a new routing abstraction layer.
