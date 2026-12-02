# Student Messaging API

## Overview

Smart Campus Assistant supports direct and group conversations, university-scoped authorization, PostgreSQL message persistence, group ownership management, and real-time notifications.

## Authentication and configuration

Use the existing frontend `apiFetch()` helper for authenticated REST requests. Requests require `Authorization: Bearer <access_token>`. The frontend base URL is `VITE_API_URL`, defaulting to `http://localhost:8000`.

## REST endpoints

| Method | Path | JSON request body |
| --- | --- | --- |
| POST | `/chats/direct` | `{"school_id":1,"recipient_username":"student_b"}` |
| POST | `/chats/groups` | `{"school_id":1,"name":"Study Group","members":["student_b"]}` |
| GET | `/chats` | None |
| POST | `/chats/{id}/messages` | `{"message_text":"Hello!"}` |
| GET | `/chats/{id}/messages?limit=50` | None |
| POST | `/chats/{id}/members` | `{"username":"student_c"}` |
| DELETE | `/chats/{id}/members/me` | None |
| POST | `/chats/{id}/transfer-ownership` | `{"new_owner_username":"student_b"}` |
| POST | `/chats/{id}/socket-ticket` | None |

All examples use fictional students and illustrative identifiers.

### Conversation responses

Direct creation returns `conversation_id`, `conversation_type`, and `created`. Existing direct conversations may be reused; self-conversations are rejected.

Group creation returns `conversation_id`, `conversation_type`, `name`, and `member_count`. The creator becomes owner. Group names are limited to 75 characters; the submitted member list must contain 1-30 entries.

The conversation list returns an array ordered by creation time, newest first:

```json
[{"conversation_id":13,"conversation_type":"group","conversation_name":"Study Group","school_id":1,"created_at":"2026-11-30T14:00:00Z"}]
```

Direct conversations may have a null name. Descriptions, categories, member counts and latest-message previews are not included in the list.

### Messages

Sending a message returns an object such as:

```json
{"message_id":301,"conversation_id":13,"sender_username":"student_a","message_text":"Hello!","sent_at":"2026-11-30T14:05:00Z"}
```

Messages must contain non-whitespace text and cannot exceed 2,000 characters. Membership and student eligibility are checked before persistence. Notifications are published after commit.

History returns an array of the same message objects, ordered by message ID ascending within the selected recent messages. The limit is 1-50, default 50. Cursor pagination is not implemented.

### Membership

Only the group owner may add eligible students or transfer ownership to an eligible existing member. Owners must transfer ownership before leaving.

Add-member responses contain `conversation_id`, `username`, and `added`. Leave responses contain `conversation_id` and `left`. Ownership-transfer responses contain `conversation_id`, `previous_owner`, `new_owner`, and `transferred`.

## Frontend field mapping

| Placeholder field | Backend field |
| --- | --- |
| group_id | conversation_id |
| group_name | conversation_name |
| username | sender_username |
| text | message_text |
| message_id | message_id |
| sent_at | sent_at |

Filter `conversation_type === "group"` for the group-only page. Derive previews from message history if needed. Handle empty lists, loading failures, and unauthorized requests. The existing UI has a 500-character input limit; the backend supports 2,000.

## WebSocket notifications

Send messages through REST, not WebSocket. Request a ticket using `POST /chats/{id}/socket-ticket`, then connect to `/chats/{id}/ws` using ws or wss as appropriate. Send the ticket as the first plain-text frame within five seconds.

Ticket response:

```json
{"ticket":"<one-time-ticket>","expires_in":30}
```

Connected event:

```json
{"type":"connected","conversation_id":13,"username":"student_a"}
```

Message event:

```json
{"type":"message","message":{"message_id":301,"conversation_id":13,"sender_username":"student_a","message_text":"Hello!","sent_at":"2026-11-30T14:05:00Z"}}
```

Tickets are single-use, conversation-scoped and expire after 30 seconds. Authenticated connections last approximately 30 seconds. Access is periodically rechecked and checked before notification delivery. Additional client text frames close the connection. Normal closure uses 1000; policy failures use 1008 (origin rejection before acceptance may appear as a failed handshake).

Request a fresh ticket for each connection. Reconnect with bounded retry delays after normal expiration while the conversation remains active. Do not repeatedly retry authorization failures. Refresh history after connecting or reconnecting and deduplicate by message ID across REST responses and notifications. History recovery is limited to the most recent 50 messages. Close old connections when switching conversations, logging out or unmounting. Do not log or persist tickets.

## Errors

Common HTTP responses: 400 invalid operation, 401 authentication failure, 403 insufficient permissions or eligibility, 404 inaccessible conversation, 422 request validation failure. Handle errors without exposing credentials or internal details.

## Database migrations

Apply `009_student_messaging_UP.sql` before `010_chat_socket_tickets_UP.sql`. Roll back with `010_chat_socket_tickets_DOWN.sql` before `009_student_messaging_DOWN.sql` only through an approved procedure; rollback removes messaging data.

Docker Compose and GitHub Actions register the UP migrations. PostgreSQL initialization scripts run only for new database volumes. Existing databases require a controlled migration procedure. Do not delete existing volumes to apply migrations. Reconcile migration numbering and shared configuration with other branches before merging.

## Deployment limitations and open decisions

- REST CORS and WebSocket connections share the trusted origin configuration in `services/origin_config.py`. Set `FRONTEND_ORIGIN` to the exact browser origin before application startup. If unset, the application permits `http://localhost:5173` and `http://127.0.0.1:5173`. A configured localhost or loopback IPv4 origin permits both development hostnames on the configured port. A configured external origin permits only that exact origin. Wildcards, credentials, paths, queries, fragments, and tested invalid ports are rejected. WebSocket connections with missing or untrusted origins are rejected before ticket authentication. Production Docker deployments must explicitly supply the correct backend environment configuration.
- The notification hub is single-process, with a bounded queue of 100 events per subscriber. Multiple workers or replicas require shared notification transport. Notifications are not durable; PostgreSQL is the source of truth.
- Messaging currently accepts matching university enrollments for open student accounts. Confirm whether secondary enrollments require separate verification before merging.
- Group descriptions, categories, direct-peer display metadata and list-level latest-message previews are not supplied by the current API.

## Testing and integration responsibilities

Backend tests are in `messaging_tests/`. They cover authorization, message validation, ticket handling, access rechecks, and REST-to-WebSocket delivery and isolation. The delivery integration test mocks authentication and persistence. Backend verification completed successfully: 97 messaging and origin tests and 278 existing regression tests passed across three separate test executions (375 total). Full pytest collection confirmed all 375 tests across 37 test files, with no inventory difference. Total reported pytest execution time was 84.21 seconds. All 10 renewed static quality checks and four fresh-process origin configuration scenarios passed. The earlier dependency vulnerability audit and database initialization checks also passed.

Both messaging migrations were successfully rolled back and reapplied in an isolated PostgreSQL database. Fresh PostgreSQL initialization executed all eight registered SQL scripts successfully. The fresh database contained 39 public tables, including four messaging tables with 24 columns, 22 constraints, 10 indexes, and an enabled membership trigger.

All fictional regression records were removed, and the temporary initialization container was removed without deleting existing Docker volumes.

A single combined regression execution, CI coverage percentage, production deployment, complete URL normalization, and compatibility with pending teammate branches remain unverified. The fresh-process checks verified application imports, REST CORS responses, shared WebSocket configuration, and invalid wildcard rejection; they did not establish live production WebSocket connectivity.

Backend responsibilities: APIs, authorization, migrations, persistence, notifications and automated backend tests.

Frontend responsibilities: replace sample APIs, map fields, reuse authenticated requests, implement socket lifecycle and deduplication, handle loading and errors, and remove the preview notice after integration.
