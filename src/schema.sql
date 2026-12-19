CREATE TABLE IF NOT EXISTS applications (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    company            TEXT NOT NULL,
    role               TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'applied'
                       CHECK (status IN ('applied','interviewing','offer','rejected','withdrawn')),
    applied_date       TEXT,   -- ISO 8601: YYYY-MM-DD
    last_contact_date  TEXT,   -- ISO 8601
    next_followup_date TEXT,   -- ISO 8601
    link               TEXT,
    notes              TEXT NOT NULL DEFAULT '',
    created_at         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);