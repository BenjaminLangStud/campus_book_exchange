BEGIN;

CREATE TABLE IF NOT EXISTS students (
    student_id TEXT PRIMARY KEY,
    username TEXT NOT NULL,
    username_key TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS book_listings (
    listing_id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    condition TEXT NOT NULL,
    asking_price TEXT NOT NULL,
    seller_id TEXT NOT NULL
        REFERENCES students (student_id),
    created_at TEXT NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('available', 'sold')),
    sold_at TEXT,
    is_listed INTEGER NOT NULL
        CHECK (is_listed IN (0, 1))
);

CREATE TABLE IF NOT EXISTS offers (
    offer_id TEXT PRIMARY KEY,
    listing_id TEXT NOT NULL
        REFERENCES book_listings (listing_id) ON DELETE CASCADE,
    sender_id TEXT NOT NULL
        REFERENCES students (student_id),
    message_text TEXT NOT NULL,
    proposed_price TEXT,
    created_at TEXT NOT NULL,
    is_read INTEGER NOT NULL
        CHECK (is_read IN (0, 1)),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'accepted', 'declined', 'withdrawn')),
    status_updated_at TEXT
);

CREATE INDEX IF NOT EXISTS offers_listing_id_idx
ON offers (listing_id);

CREATE INDEX IF NOT EXISTS listings_status_idx
ON book_listings (status);

CREATE INDEX IF NOT EXISTS listings_visibility_idx
ON book_listings (is_listed);

CREATE INDEX IF NOT EXISTS listings_seller_idx
ON book_listings (seller_id);

CREATE INDEX IF NOT EXISTS listings_created_at_idx
ON book_listings (created_at);

CREATE INDEX IF NOT EXISTS listings_sold_at_idx
ON book_listings (sold_at);

CREATE INDEX IF NOT EXISTS listings_title_idx
ON book_listings (title);

CREATE INDEX IF NOT EXISTS listings_author_idx
ON book_listings (author);

CREATE INDEX IF NOT EXISTS listings_condition_idx
ON book_listings (condition);

CREATE INDEX IF NOT EXISTS listings_price_idx
ON book_listings (asking_price);

COMMIT;
