-- Single-use WebSocket connection tickets.
-- Stores hashes of ticket IDs, never the original JWT.

CREATE TABLE chat_socket_tickets (
    ticket_hash CHAR(64) PRIMARY KEY
        CHECK (ticket_hash ~ '^[0-9a-f]{64}$'),

    conversation_id BIGINT NOT NULL
        REFERENCES chat_conversations(conversation_id)
        ON DELETE CASCADE,

    username TEXT NOT NULL
        REFERENCES users(username)
        ON DELETE CASCADE,

    session_id UUID NOT NULL,

    issued_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    expires_at TIMESTAMPTZ NOT NULL,

    consumed_at TIMESTAMPTZ,

    CONSTRAINT valid_ticket_expiration
        CHECK (expires_at > issued_at)
);

CREATE INDEX idx_chat_socket_tickets_expiration
    ON chat_socket_tickets(expires_at);

CREATE INDEX idx_chat_socket_tickets_session
    ON chat_socket_tickets(session_id);
