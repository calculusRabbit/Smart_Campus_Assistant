BEGIN;

DROP INDEX idx_auth_sessions_prev_refresh;
DROP INDEX uq_auth_sessions_refresh;
DROP INDEX idx_auth_sessions_expires;
DROP INDEX uq_users_username;

DROP TABLE Password_resets;
DROP TABLE Auth_sessions;

COMMIT;