-- Roll back student messaging tables.
-- WARNING: This deletes all stored messaging data if executed.

DROP TABLE IF EXISTS chat_messages;
DROP TABLE IF EXISTS chat_members;
DROP TABLE IF EXISTS chat_conversations;

DROP FUNCTION IF EXISTS enforce_direct_chat_members();
