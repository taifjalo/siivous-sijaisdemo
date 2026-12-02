-- Cleaning substitute planner: database schema (SQLite).
-- All data is fictional. The same data model moves to MySQL/MariaDB with small type changes
-- (e.g. TEXT keys to VARCHAR, dates to DATE/TIME).

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS offers;
DROP TABLE IF EXISTS decision_log;
DROP TABLE IF EXISTS absences;
DROP TABLE IF EXISTS visits;
DROP TABLE IF EXISTS customer_blocks;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS cleaner_languages;
DROP TABLE IF EXISTS cleaner_skills;
DROP TABLE IF EXISTS cleaners;
DROP TABLE IF EXISTS area_travel;

-- Travel time between areas in minutes (fictional).
CREATE TABLE area_travel (
    area_a  TEXT    NOT NULL,
    area_b  TEXT    NOT NULL,
    minutes INTEGER NOT NULL CHECK (minutes >= 0),
    PRIMARY KEY (area_a, area_b)
);

CREATE TABLE cleaners (
    id                  INTEGER PRIMARY KEY,
    name                TEXT    NOT NULL,
    area                TEXT    NOT NULL,
    max_minutes_per_day INTEGER NOT NULL CHECK (max_minutes_per_day > 0),
    -- Cleaner does not work in homes with pets. The reason is deliberately not stored.
    no_pet_homes        INTEGER NOT NULL DEFAULT 0 CHECK (no_pet_homes IN (0, 1))
);

CREATE TABLE cleaner_skills (
    cleaner_id INTEGER NOT NULL REFERENCES cleaners(id),
    skill      TEXT    NOT NULL CHECK (skill IN ('home_cleaning', 'window_cleaning', 'move_out_cleaning')),
    PRIMARY KEY (cleaner_id, skill)
);

CREATE TABLE cleaner_languages (
    cleaner_id INTEGER NOT NULL REFERENCES cleaners(id),
    language   TEXT    NOT NULL,
    PRIMARY KEY (cleaner_id, language)
);

CREATE TABLE customers (
    id                 INTEGER PRIMARY KEY,
    name               TEXT    NOT NULL,
    area               TEXT    NOT NULL,
    pets               TEXT    NOT NULL DEFAULT 'none' CHECK (pets IN ('none', 'cat', 'dog', 'rabbit', 'other')),
    language           TEXT    NOT NULL DEFAULT 'fi',
    access             TEXT    NOT NULL
                       CHECK (access IN ('door_code', 'key_at_office', 'key_with_regular_cleaner', 'customer_home')),
    regular_cleaner_id INTEGER REFERENCES cleaners(id)
);

-- Customer has asked that this cleaner is not sent to them.
CREATE TABLE customer_blocks (
    customer_id INTEGER NOT NULL REFERENCES customers(id),
    cleaner_id  INTEGER NOT NULL REFERENCES cleaners(id),
    PRIMARY KEY (customer_id, cleaner_id)
);

CREATE TABLE visits (
    id           INTEGER PRIMARY KEY,
    customer_id  INTEGER NOT NULL REFERENCES customers(id),
    cleaner_id   INTEGER REFERENCES cleaners(id),       -- NULL = not assigned yet
    date         TEXT    NOT NULL,                      -- 'YYYY-MM-DD'
    start_time   TEXT    NOT NULL,                      -- 'HH:MM'
    duration_min INTEGER NOT NULL CHECK (duration_min > 0),
    service      TEXT    NOT NULL CHECK (service IN ('home_cleaning', 'window_cleaning', 'move_out_cleaning')),
    status       TEXT    NOT NULL DEFAULT 'planned'
                 CHECK (status IN ('planned', 'done', 'no_substitute', 'rescheduled'))
);

CREATE INDEX idx_visits_date_cleaner ON visits (date, cleaner_id);
CREATE INDEX idx_visits_history ON visits (customer_id, cleaner_id, status);

-- Absence stores only the period, never the reason (health data is a special category).
CREATE TABLE absences (
    id         INTEGER PRIMARY KEY,
    cleaner_id INTEGER NOT NULL REFERENCES cleaners(id),
    start_date TEXT    NOT NULL,
    end_date   TEXT    NOT NULL,
    created_at TEXT    NOT NULL,                      -- 'YYYY-MM-DD HH:MM', when it was registered
    CHECK (end_date >= start_date)
);

-- Every supervisor decision with its reason.
CREATE TABLE decision_log (
    id             INTEGER PRIMARY KEY,
    created_at     TEXT    NOT NULL,
    visit_id       INTEGER NOT NULL REFERENCES visits(id),
    old_cleaner_id INTEGER REFERENCES cleaners(id),
    new_cleaner_id INTEGER REFERENCES cleaners(id),
    action         TEXT    NOT NULL
                   CHECK (action IN ('assigned', 'substitute_chosen', 'rescheduled', 'call_customer',
                                     'offered', 'offer_accepted')),
    reason         TEXT    NOT NULL
);

-- A visit offered to a cleaner, who decides whether to take the extra work.
-- Round 1 goes to the best suggestion, round 2 to the next ones. A decline stores no reason.
CREATE TABLE offers (
    id         INTEGER PRIMARY KEY,
    visit_id   INTEGER NOT NULL REFERENCES visits(id),
    cleaner_id INTEGER NOT NULL REFERENCES cleaners(id),
    round      INTEGER NOT NULL CHECK (round IN (1, 2)),
    status     TEXT    NOT NULL DEFAULT 'open'
               CHECK (status IN ('open', 'accepted', 'declined', 'expired', 'cancelled')),
    sent_at    TEXT    NOT NULL,                      -- 'YYYY-MM-DD HH:MM:SS'
    expires_at TEXT    NOT NULL,
    UNIQUE (visit_id, cleaner_id)
);

CREATE INDEX idx_offers_open ON offers (status, expires_at);
