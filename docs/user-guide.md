# Student Usage Guide

## Create an account and log in

1. Open the application and select **Register** or visit `/register`.
2. Choose a username and password. Usernames are unique without regard to letter case.
3. Log in using the new account.

Accounts are stored in the application's SQLite database and remain available after restarts. The app does not currently verify university affiliation or email addresses.

Signed-out students use the **Account** navigation link. It provides Log in and Register tabs. `/login` and `/register` remain available as compatibility URLs.

## Browse listings

Open **Browse books** or visit `/books`. Listings show the title, author, condition, and asking price. Available books and sold books still within their retention period appear together; sold books display a **Sold** label.

Only listed books appear to other students. If you own an unlisted book, it remains visible on your own browse page with an **Unlisted** label. Prices are entered as positive numeric amounts and shown in euros (€).

Use the browse controls to search titles and authors, filter by status or condition, set minimum and maximum prices, and change sorting. Results are displayed in pages of 20 listings. Use **Reset** to clear all browse filters.

An unlisted book can remain visible to its seller and to a student who has a pending offer for it. It stays hidden from other students and cannot accept a new offer. When that student's offer is resolved, the pending-offer visibility exception ends.

## List a book

1. Log in to the account that will own the listing.
2. Select **List a book**.
3. Enter the title, author, condition, and a positive asking price.
4. Submit the form. The listing appears in the browse view and is associated with the logged-in account.

Listed books are public to anyone who can access the application. Do not include private information in book details.

## Make an offer

1. Log in and browse to another student's available, listed book. If you start signed out, log in from the book page and you will return to its offer form.
2. Select **Make an offer**.
3. Enter a message and, optionally, a positive proposed price in euros, then submit it.

The seller can view offers for their books from **Offers** in the navigation. New offers show an unread count beside **Offers** and a **New offer** badge on the seller's listing. Opening the inbox marks those offers as read. Offer messages are only shown to the seller; buyers cannot view sent offers in the seller inbox. Students cannot offer on their own books, and sold or unlisted books do not accept new offers. Unlisting a book does not delete offers already received for it.

Offers are messages only. The app does not provide replies, email notifications, payments, or arrangements for exchanging the book. Avoid including private information in messages.

From **Offers**, sellers can accept or decline pending offers. Accepting an offer marks the listing sold; declining leaves the listing available. A second status change is not allowed for an already accepted or declined offer.

Use the **Offers** navigation link to open the tabbed offer page. The **Received** tab shows offers for your listings, and the **Sent** tab shows offers submitted by your account. Buyers can see only their own sent offers and can withdraw an offer while it is pending. Accepted, declined, and withdrawn offers retain their status for reference. `/offers/sent` remains available as a compatibility redirect to the Sent tab.

## Unlist a book

On one of your listings, select **Unlist book** and confirm to hide it from other students' browse pages. You can still see and manage it on your own browse page. Select **List book again** to make it publicly visible and allow new offers.

## Edit or delete a book

On a listing you own, select **Edit book** to change its title, author, condition, or asking price. The listing keeps its current sold or listed status.

Select **Delete book** and confirm to permanently remove the listing. All offers associated with the deleted listing are removed. Only the seller can edit or delete their listing.

A listing with pending offers cannot be permanently deleted until every pending offer is accepted or declined. The delete action instead shows how many pending offers need resolution and links to the seller inbox.

## Mark a book sold

On an available listing owned by the current account, select **Mark as sold** and confirm the action. The listing remains visible with a **Sold** label for seven days from the time it was marked sold. Other accounts cannot mark the listing sold.

Marking a book sold only records its status. The app does not process a purchase, transfer money, or arrange a handoff.

## Expiry

Sold listings are deleted at or after the seven-day threshold when the app next receives a request. If the app is idle at the expiry time, the listing remains in the database until a later request triggers cleanup. Offers associated with an expired listing are deleted along with it. Unsold listings do not expire.

Accounts, listings, and offers are stored in SQLite at `<Flask instance_path>/campus_book_exchange.sqlite3` by default. Application integrations can select another file using the Flask `DATABASE_PATH` setting. Existing in-memory data is not imported. Back up the database with the application stopped.
