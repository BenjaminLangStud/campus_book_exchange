# Student Usage Guide

## Create an account and log in

1. Open the application and select **Register** or visit `/register`.
2. Choose a username and password. Usernames are unique without regard to letter case.
3. Log in using the new account.

Accounts are held in memory and disappear when the application process restarts. The app does not currently verify university affiliation or email addresses.

## Browse listings

Open **Browse books** or visit `/books`. Listings show the title, author, condition, and asking price. Available books and sold books still within their retention period appear together; sold books display a **Sold** label.

The asking price is a positive numeric amount. The app does not define or display a currency.

## List a book

1. Log in to the account that will own the listing.
2. Select **List a book**.
3. Enter the title, author, condition, and a positive asking price.
4. Submit the form. The listing appears in the browse view and is associated with the logged-in account.

Listings are public to anyone who can access the application. Do not include private information in book details.

## Mark a book sold

On an available listing owned by the current account, select **Mark as sold** and confirm the action. The listing remains visible with a **Sold** label for seven days from the time it was marked sold. Other accounts cannot mark the listing sold.

Marking a book sold only records its status. The app does not process a purchase, transfer money, or arrange a handoff.

## Expiry

Sold listings are deleted at or after the seven-day threshold when the app next receives a request. If the app is idle at the expiry time, the listing remains in memory until a later request triggers cleanup. Unsold listings do not expire.
