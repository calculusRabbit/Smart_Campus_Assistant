BEGIN;

CREATE TABLE IF NOT EXISTS Auth_sessions (
    session_id UUID PRIMARY KEY,
    username TEXT NOT NULL REFERENCES Users(username)
        ON UPDATE CASCADE ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    refresh_hash TEXT,
    prev_refresh_hash TEXT,
    refresh_rotated_at TIMESTAMPTZ,
    CHECK (expires_at > created_at)
);

CREATE INDEX idx_auth_sessions_username ON Auth_sessions(username);

-- fails if existing rows contain collisions (intended)
-- username is case-insensitive
CREATE UNIQUE INDEX uq_users_username ON Users(lower(username));
CREATE INDEX idx_auth_sessions_expires ON Auth_sessions(expires_at);
CREATE UNIQUE INDEX uq_auth_sessions_refresh ON Auth_sessions(refresh_hash);
CREATE INDEX idx_auth_sessions_prev_refresh ON Auth_sessions(prev_refresh_hash);

-- single-use password reset links
CREATE TABLE Password_resets (
    token_hash TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE REFERENCES Users(username)
        ON UPDATE CASCADE ON DELETE CASCADE,
    expires_at TIMESTAMPTZ NOT NULL
);

COMMIT;