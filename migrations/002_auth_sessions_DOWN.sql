BEGIN;

DROP INDEX uq_students_email;
DROP INDEX uq_users_username;

DROP TABLE Auth_sessions;

COMMIT;