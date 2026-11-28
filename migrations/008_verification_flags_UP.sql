BEGIN;

CREATE TABLE Verification_flags (
    student_id INTEGER PRIMARY KEY REFERENCES Students(student_id) ON DELETE CASCADE,
    school_id INTEGER NOT NULL REFERENCES Schools(school_id),
    email TEXT NOT NULL CHECK (email ~ '^[a-z0-9._%+-]+@[a-z0-9.-]+\.edu$'),
    reasons TEXT[] NOT NULL CHECK (CARDINALITY(reasons) > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMIT;