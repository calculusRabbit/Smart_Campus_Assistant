# Automatic Course-Based Study Groups

## Overview

The Smart Campus Assistant automatically creates study groups
for students who share an interest in the same university course.

The feature integrates with the existing student messaging
system and provides consent-based group membership.

## Features

- Automatic grouping based on shared course interests.
- Explicit student opt-in.
- University-specific course matching.
- Minimum of two eligible students to create a group.
- Automatic group chat creation.
- Duplicate group prevention.
- Automatic membership synchronization.
- Persistent leave and rejoin preferences.
- Integration with existing REST and WebSocket messaging.
- System-managed automatic study groups.

## Matching Rules

Students must:

1. Have an active and eligible student account.
2. Be enrolled at the university offering the course.
3. Have automatic grouping enabled.
4. Have selected the same course.
5. Allow automatic membership for that course.

Matching uses exact course IDs, not course names.

## Database Migration

Migration 012 introduces three tables:

- student_course_grouping_preferences
- student_course_interests
- course_study_groups

The migration includes foreign keys, uniqueness constraints,
matching indexes and rollback safeguards.

Existing databases must apply migration 012 before using
the automatic grouping endpoints.

## Authentication

All automatic grouping endpoints require authentication.

Students cannot join automatic study groups belonging
to universities where they are not enrolled.

## REST API Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | /course-grouping/preferences | Retrieve grouping preference |
| PUT | /course-grouping/preferences | Enable or disable grouping |
| GET | /course-interests | Retrieve selected courses |
| POST | /course-interests | Add a course interest |
| DELETE | /course-interests/{course_id} | Remove a course interest |
| GET | /study-groups | List active automatic study groups |
| POST | /study-groups/{group_id}/leave | Leave a study group |
| POST | /study-groups/{group_id}/rejoin | Rejoin a study group |

## Enable Automatic Grouping

PUT /course-grouping/preferences

Request:

```json
{
  "enabled": true
}
```

Response:

```json
{
  "enabled": true
}
```

Automatic grouping is disabled by default.

## Add Course Interest

POST /course-interests

Request:

```json
{
  "course_id": 101
}
```

Example response:

```json
{
  "course_id": 101,
  "created": true
}
```

The course ID must exist and belong to a university
where the authenticated student is enrolled.

The course ID above is illustrative.

When two or more eligible students select the same
course, the backend creates an automatic study group
and its associated messaging conversation.

## Group Membership

Students can leave automatic study groups without
being immediately added back by synchronization.

Students can explicitly rejoin an eligible group
while automatic grouping remains enabled.

Removing a course interest or disabling automatic
grouping revokes the corresponding memberships.

Removing and explicitly adding an interest again
restores its default course-level auto-join preference.

Existing groups may remain after membership falls
below the initial two-student creation threshold.

## Messaging Integration

Automatic study groups use the existing chat system.

Students can access eligible conversations through:

- GET /chats
- GET /chats/{conversation_id}/messages
- POST /chats/{conversation_id}/messages
- POST /chats/{conversation_id}/socket-ticket
- WebSocket /chats/{conversation_id}/ws

Automatic study groups are system-managed.

Manual invitations and ownership transfers are prohibited.

Leaving through the existing chat endpoint also updates
the automatic membership preference.

## Security and Consistency

- Authentication and university eligibility checks.
- Explicit consent before automatic membership.
- Account eligibility validation.
- Database-level uniqueness and referential integrity.
- Transaction-level PostgreSQL advisory locking.
- Authorization checks for automatic chat access.
- Protection against duplicate group creation.

## Backend Verification

Final local regression results:

- Database migrations: 12 passed.
- Database tables: 45.
- Automatic grouping tests: 22 passed.
- Complete backend regression: 551 passed.
- Subtests: 37 passed.
- Failures: 0.
- Errors: 0.
- Skipped: 0.
- Total coverage: 67.72%.
- Line coverage: 70.30%.
- Branch coverage: 58.66%.
- Required total coverage: 60%.

Previously failed messaging tests were updated to reflect
the additional authorization queries.

The scraper regression test uses a temporary writable
working directory.

## Demonstration Workflow

1. Authenticate two eligible students at the same university.
2. Enable automatic grouping for both students.
3. Add the same valid course interest for both students.
4. Retrieve their automatic study groups.
5. Retrieve the associated messaging conversation.
6. Send and retrieve a message.
7. Leave the study group.
8. Verify that automatic membership is revoked.
9. Explicitly rejoin the study group.

The API can be demonstrated through FastAPI Swagger UI
at /docs when the backend is running.

## Current Scope and Limitations

This implementation covers backend functionality.

Frontend integration is outside this backend delivery.

Dedicated concurrent-request stress testing remains
outstanding, although transaction locking and duplicate
prevention are implemented.

Membership synchronization occurs through grouping
operations. Account eligibility is also checked during
automatic chat authorization.

Chat notifications are outside the current scope.

## Technology

- Python 3.12
- FastAPI
- PostgreSQL 16
- psycopg
- Docker Compose
- Pytest
