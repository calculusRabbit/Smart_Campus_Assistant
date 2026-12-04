# Smart Campus Assistant Platform

**Live application:** https://sca-app.me  
**Release:** `v1.0.0-RELEASE`

## Overview

The Smart Campus Assistant Platform is a web-based application designed to make university information easier for students to access. Campus information is often distributed across different systems, making it difficult to quickly find information about courses, professors, dining, academic deadlines, and campus events.

The platform brings this information together through a student dashboard, an ML recommendation engine, and an LLM chatbot. The final prototype adds verified student accounts, professor and campus reviews, student messaging, and a production deployment at [sca-app.me](https://sca-app.me). Students can explore campus resources, manage their interests, message classmates, and receive personalized event recommendations.

## Final Prototype Features

- Student dashboard with campus information, a weekly schedule, and event recommendations
- Secure signup and login with Argon2 password hashing, short-lived access tokens, rotating refresh sessions, password reset by email, and ALTCHA CAPTCHA challenges
- Student verification: school-email one-time codes (OTP), SSO through studid, and manual document review for students who cannot verify automatically
- Institution search backed by the College Scorecard API, so students can sign up with their own school
- Account deactivation with a 30-day restore window and soft deletion
- Student profiles, majors, and interest management
- Campus events, dining, courses, professor information, and academic deadlines
- Professor, dining, and campus-resource reviews with ratings, voting, filters, comparison, and live RateMyProfessors data
- Professor appointment requests and request history
- Direct and group student messaging with REST endpoints and WebSocket notifications
- ML Classifier page for predicting event categories from a title and description
- Interest-based event recommendations using semantic similarity and ML theme scoring
- WSU faculty, course, dining, and event data collection, with ShockerSync event links
- Natural-language chatbot with structured database responses and retrieval-augmented generation (RAG)
- Campus knowledge collection, document processing, and semantic search
- PostgreSQL database with pgvector support
- REST API with interactive documentation, plus `/health` and `/ready` probes
- Light and dark themes, accessibility testing, containerized development environment, and automated testing


## Production Deployment

| Item | Details |
| --- | --- |
| Domain | `sca-app.me`, registered with Namecheap |
| Hosting | Oracle Cloud Infrastructure (OCI) free tier |
| DNS, CDN and edge security | Cloudflare (free plan) |
| Transactional and support email | Mailjet, sending from the `mail.sca-app.me` subdomain |
| Inbound email | Cloudflare mail forwarding |

### Cloudflare Protection

Traffic reaches the application through Cloudflare, which provides:

- DNS management for `sca-app.me`
- Geoblocking that allows US IP addresses only
- DDoS protection
- Rate limiting at the edge, in addition to the application's own limits
- Malicious-user and bot protection
- Mail forwarding for the project's addresses

### Email

| Address | Purpose |
| --- | --- |
| `no-reply@mail.sca-app.me` | Automated email sent through Mailjet: one-time verification codes (OTPs), password reset links, and similar notices |
| `admin@mail.sca-app.me` | Administrative contact |
| `support@mail.sca-app.me` | Support and inquiries |

The backend sends email through the Mailjet API using `MAILJET_API_KEY`, `MAILJET_API_SECRET`, and `MAILJET_FROM`. For production, set `MAILJET_FROM=no-reply@mail.sca-app.me`.


## Technology Stack

### Backend

- Python 3.12
- FastAPI and Uvicorn
- Psycopg 3
- Pydantic
- PyJWT and pwdlib (Argon2)
- ALTCHA for CAPTCHA
- HTTPX for Mailjet, College Scorecard, API Ninjas, and studid requests

### Frontend

- React 19
- React Router 7
- Vite 8
- FullCalendar for the weekly schedule
- JavaScript, HTML, and CSS modules
- Node.js 22 for the containerized frontend

### Database

- PostgreSQL 16 (`pgvector/pgvector:pg16`)
- pgvector

### AI and Recommendations

- Sentence Transformers: `sentence-transformers/all-MiniLM-L6-v2`
- FAISS for semantic retrieval
- Ollama for local language-model inference
- `qwen3-direct`, based on `qwen3:4b`
- Category-based and semantic event recommendation services
- Scikit-learn event classifiers using TF-IDF and logistic regression

### External Services

- Mailjet (transactional email)
- Cloudflare (DNS, edge security, mail forwarding)
- College Scorecard API (institution search)
- API Ninjas University API (institution identity matching)
- studid (SSO-based student verification)
- RateMyProfessors (live professor reviews)

### Development and Quality Tools

- Docker and Docker Compose
- Pytest and pytest-cov
- Playwright and axe-core for browser E2E and accessibility tests
- Ruff, ESLint, and Prettier
- GitHub Actions and Dependabot
- Gitleaks
- Mypy, Bandit, Complexipy, pip-audit, and npm audit for additional analysis

## System Architecture

```mermaid
flowchart TD
    Student[Student] --> Cloudflare[Cloudflare: DNS / Geoblocking / DDoS / Rate Limiting]
    Cloudflare --> Frontend[React / Vite Frontend]
    Frontend --> API[FastAPI REST API]
    Frontend -. WebSocket .-> Chat
    API --> Auth[Auth / Sessions / CAPTCHA]
    API --> Verification[Student Verification]
    Verification --> Mailjet[Mailjet Email]
    Verification --> Studid[studid SSO]
    Verification --> Scorecard[College Scorecard / API Ninjas]
    API --> Database[PostgreSQL / pgvector]
    API --> Recommendations[Event Recommendation Services]
    Recommendations --> EventIndex[Semantic Event Data / FAISS]
    Recommendations --> ML[ML Category Predictions / Theme Scoring]
    API --> Appointments[Professor Appointment Requests]
    Appointments --> Database
    API --> Reviews[Reviews Service]
    Reviews --> Database
    Reviews --> RMP[RateMyProfessors]
    API --> Chat[Student Messaging]
    Chat --> Database
    API --> ChatBot[Chat Intent Routing]
    ChatBot --> Database
    ChatBot --> RAG[RAG Pipeline]
    RAG --> Retrieval[Document Embeddings / FAISS]
    RAG --> Ollama[Ollama Inference]
    Collection[Campus Web Collection] --> Processing[Filtering / Chunking / Ingestion]
    Processing --> Retrieval
```

The frontend communicates with the backend through `frontend/src/api.js`. The backend retrieves campus information, stores student interests, appointment requests, reviews, and messages, and generates recommendations. Chatbot requests use structured campus data first and use the RAG pipeline for additional campus knowledge when enabled.

The RAG pipeline retrieves relevant document chunks and sends them to Ollama to generate source-grounded responses. Document search uses FAISS artifacts; PostgreSQL stores the platform's relational data and defines vector-enabled knowledge tables.

Additional documentation:

- [Architecture Overview](https://github.com/calculusrabbit/smart_campus_assistant/wiki/Architecture-Overview)
- [Database Schema](https://github.com/calculusrabbit/smart_campus_assistant/wiki/Database-Schema)
- [Core Conventions](https://github.com/calculusrabbit/smart_campus_assistant/wiki/Core-Conventions)
- [Developer Onboarding](docs/DEVELOPER_ONBOARDING.md)
- [Student Messaging API](docs/STUDENT_MESSAGING_API.md)
- [QA Test Log](docs/QA_TEST_LOG.md)

## Repository Structure

```text
frontend/                       React student interface
  src/pages/                    Dashboard, reviews, appointments, group chat, profile, verification
  src/components/               Nav bar, CAPTCHA, institution picker, schedule, review explorer
  e2e/                          Playwright end-to-end and accessibility tests
main.py                         FastAPI app, health probes, campus routes, chatbot handling
auth.py                         Tokens, sessions, password hashing, current-user dependencies
auth_models.py                  Signup and login request models
models.py                       API request models
database.py                     Database access and response formatting
routers/
  auth.py                       Signup, login, refresh, logout, password reset, account deletion
  verification.py               Institutions, OTP, studid SSO, manual verification, admin review
  reviews.py                    Review search, filters, comparison, posting, voting
  chat.py                       Student messaging REST endpoints
  chat_ws.py                    Student messaging WebSocket endpoint
services/
  auth_service.py               Signup and login logic
  verification_service.py       OTP, SSO, manual verification, and flagging logic
  institution_service.py        College Scorecard institution search
  institution_identity.py       Institution identity and email-domain matching
  captcha_service.py            Single-use ALTCHA challenges
  mailer.py                     Mailjet email delivery
  rate_limit.py                 Sliding-window request and abuse limits
  origin_config.py              Trusted browser origins for REST and WebSocket
  username_policy.py            Username and display-name rules
  password_service.py           Password policy and reset handling
  chat_*.py                     Messaging, live notifications, socket tickets and access
  reviews.py                    Review queries and scoring
  review_filters.py             Review filter handling
  review_models.py              Review request models
  rmp.py                        Live RateMyProfessors lookups
  event_recommender.py          Semantic event recommendations
  recommendation_service.py     Interest and category matching
  recommender_config.py         Recommendation settings
  interest_expansion.py         Interest expansion for matching
  appointments.py               Appointment requests and history
  ml/                           Event classifiers, training scripts, and models
  rag/                          Retrieval, generation, and knowledge processing
    data/                       Document data and FAISS artifacts
    processing/                 Filtering, chunking, and ingestion
    scrapers/                   Campus information collection and database sync
    tests/                      RAG and scraper tests
scripts/
  new_admin.py                  Create an administrator account
  review.py                     Review manual verifications from the command line
static/                         Backend-served web interface
tests/                          API, auth, verification, database, recommendation, and chat tests
messaging_tests/                Messaging, WebSocket, ticket, and origin tests
docs/                           Developer documentation and QA logs
migrations/                     Numbered schema migrations (001-011) with rollbacks
seed.py                         Development/test seeding entry point
dummy_data_populator_v0.6.0.py  Synthetic data generator
Makefile                        Shortcuts for backend tests and E2E tests
.github/workflows/              Automated CI, quality checks, and PR validation
AI_USAGE_LOG.md                 AI usage and verification records
```

The frontend uses React Router with route guards: logged-out users are sent to `/login`, and unverified students are sent to `/verification` until their account is open. Backend responsibilities are separated into API routing, services, data access, request validation, recommendation services, and RAG processing. Business logic such as matching, ranking, verification, and messaging lives in services, apart from the UI and API routes.

## Database

The database supports the following domains:

| Domain | Tables |
| --- | --- |
| Institutions and locations | `schools`, `departments`, `locations` |
| Accounts and sessions | `users`, `auth_sessions`, `password_resets`, `captcha_challenges` |
| Students and verification | `students`, `authentications`, `authentication_documents`, `enrollment_otps`, `studid_verifications`, `student_sso_evidence`, `verification_flags` |
| Academics | `courses`, `sessions`, `instructors`, `offerings`, `enrolments`, `registrations`, `attendance`, `deadlines`, `appointments` |
| Events | `events`, `event_responses`, `event_embeddings` |
| Dining | `dining`, `dining_items` |
| Reviews | `reviews_generic`, `review_replies`, `review_votes`, `reviews_educational`, `reviews_dining`, `reviews_resources` |
| Communities | `groups`, `memberships`, `notifications` |
| Student messaging | `chat_conversations`, `chat_members`, `chat_messages`, `chat_socket_tickets` |
| Campus knowledge | `scraped_information` |

The schema defines relational constraints, validation checks, indexes, trigger functions, and 384-dimensional vector columns. Student interests are stored in `students.interests`; professor-facing API responses are assembled from instructor data. See the [Database Schema](https://github.com/calculusrabbit/smart_campus_assistant/wiki/Database-Schema) wiki page for column-level detail.

### Migrations

| Migration | Purpose |
| --- | --- |
| `001_initial` | Core campus, student, review, group, and knowledge tables |
| `002_auth_sessions` | Auth sessions, password resets, case-insensitive usernames |
| `003_professor_appointments` | Professor appointment requests |
| `004_verification` | Verification method/reason, uploaded documents, enrollment OTPs, CAPTCHA challenges, `schools.scorecard_id` |
| `005_student_profile` | `enrolments.degree_level` |
| `006_studid` | studid identity columns and verification records |
| `007_verification_binding` | Binds OTP and studid verification to a school; SSO evidence |
| `008_verification_flags` | Flags for verifications that need review |
| `009_review_cleanup` | Review trigger also deletes the uploaded document |
| `010_student_messaging` | Conversations, members, and messages |
| `011_chat_socket_tickets` | Single-use WebSocket tickets |

## Environment Variables

Copy the sanitized configuration template before starting the application:

```bash
cp .env.example .env
```

Set a local database password and signing key, and configure the following values as needed:

| Variable | Purpose | Default / example |
| --- | --- | --- |
| `POSTGRES_DB` | Database name | `smart_campus` |
| `POSTGRES_USER` | Database username | `smartcampus` |
| `POSTGRES_PASSWORD` | Database password (required) | Set locally |
| `POSTGRES_HOST` | Database hostname inside Compose | `db` |
| `POSTGRES_PORT` | Internal database port | `5432` |
| `API_HOST_PORT` | Backend host port | `8000` |
| `FRONTEND_HOST_PORT` | Frontend host port | `5173` |
| `JWT_KEY` | Token signing key, at least 32 bytes (required); generate with `openssl rand -hex 32` | Set locally |
| `FRONTEND_ORIGIN` | Trusted browser origin for CORS and WebSocket | `http://localhost:5173`; `https://sca-app.me` in production |
| `COOKIE_SECURE` | Send the refresh cookie only over HTTPS; set `false` only if a browser refuses Secure cookies on plain-http localhost | `true` |
| `RAG_ENABLED` | Enable the RAG chat fallback | `true` |
| `HF_TOKEN` | Optional Hugging Face access token | Leave empty unless needed |
| `SCORECARD_API_KEY` | College Scorecard API key for institution search | Required for signup |
| `API_NINJAS_API_KEY` | API Ninjas University API key for institution identity | Required for verification |
| `MAILJET_API_KEY` | Mailjet API key | Required for email |
| `MAILJET_API_SECRET` | Mailjet API secret | Required for email |
| `MAILJET_FROM` | Sender address | `no-reply@mail.sca-app.me` |
| `STUDID_RETURN_URL` | HTTPS page shown after studid SSO | Production page |
| `STUDID_LOG_RAW` | Log raw studid responses: `console`, `backend`, or `both`. Development only | Leave empty |
| `RMP_CACHE_SECONDS` | In-memory cache time for live RateMyProfessors lookups | `600` |
| `RMP_TIMEOUT_SECONDS` | Longest wait for RateMyProfessors per request | `20` |
| `RMP_MAX_FANOUT` | Instructors checked on an unscoped keyword search | `25` |

Compose also accepts `DB_MEMORY_LIMIT`, `BACKEND_MEMORY_LIMIT`, and `FRONTEND_MEMORY_LIMIT` for container resource limits. The `APP_ENV` setting authorizes synthetic database seeding when explicitly set to `development` or `test`.

Use the default application ports with the current API client and CORS configuration. The database is accessible to Compose services without publishing a host port. Model names, Ollama connectivity, retrieval paths, and chunk settings are configured in `services/rag/config.py`.

Do not commit `.env`, access tokens, API keys, database credentials, or real student information.

## Running with Docker

### Prerequisites

- Git
- Docker and Docker Compose v2
- Ollama for local AI-generated responses
- Node.js 22 and npm for local frontend development

### Start the Application

```bash
git clone [https://github.com/calculusrabbit/smart_campus_assistant.git](https://github.com/calculusrabbit/smart_campus_assistant.git)
cd smart_campus_assistant
cp .env.example .env
```

Edit `.env` and set `POSTGRES_PASSWORD` and `JWT_KEY`. For a database-backed demonstration without AI generation, set `RAG_ENABLED=false`. Email, institution search, and verification features need their API keys; without them those endpoints return a 503 error. For plain-http localhost, set `COOKIE_SECURE=false` if your browser refuses the refresh cookie.

The frontend lockfile is included. Use `npm ci` from `frontend/` for local frontend development.

Build and start the development stack:

```bash
docker compose up --build
```

| Component | URL |
| --- | --- |
| Student interface | http://localhost:5173 |
| Backend web interface | http://localhost:8000 |
| Interactive API documentation | http://localhost:8000/docs |
| OpenAPI specification | http://localhost:8000/openapi.json |
| Liveness probe | http://localhost:8000/health |
| Readiness probe | http://localhost:8000/ready |

Inspect services and logs:

```bash
docker compose ps
docker compose logs --tail=100 backend frontend db
```

Stop the application:

```bash
docker compose down
```

Named volumes preserve local data between runs. Use volume deletion only for an intentional disposable-environment reset.

## Database Setup and Schema Changes

Migrations live in `migrations/`, each with an `_UP.sql` and an `_aDOWN.sql` rollback. When Compose creates a new database volume, PostgreSQL applies the migrations mounted in `docker-compose.yml` in order.

To apply a migration to an existing database, run it from the repository root:

```bash
docker compose exec -T db sh -c \
  'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' \
  < migrations/011_chat_socket_tickets_UP.sql
```

To roll it back, run the matching `_DOWN.sql` file the same way.

For schema work:

- Pair changes with executable rollback scripts and verify both directions on a disposable database.
- Number new migrations in sequence and add them to `docker-compose.yml` and the CI workflow.
- Record migration and rollback results in the associated GitHub Issue.
- Back up existing data before applying changes.

## Seed Data

Populate a disposable local database with synthetic data:

```bash
docker compose exec -e APP_ENV=development backend python seed.py
```

This resets application data and invokes `dummy_data_populator_v0.6.0.py`. Use only a verified development/test database. Synthetic data supports repeatable testing and demonstrations without exposing real student records.

### Administrator Accounts

Administrators review manual verification submissions. Create one inside the backend container:

```bash
docker compose exec backend python -m scripts.new_admin reviewer_1
```

Then review submissions from the command line (set `ADMIN_USERNAME` and, optionally, `API_URL`):

```bash
docker compose exec backend python -m scripts.review list
docker compose exec backend python -m scripts.review approve <id> "optional note"
docker compose exec backend python -m scripts.review deny <id> "reason shown to the student"
```

## Authentication and Verification

- **Passwords:** hashed with Argon2. Usernames are case-insensitive, and the username policy blocks reserved, impersonating, and profane names.
- **Sessions:** a 15-minute access token (JWT) is renewed through an `HttpOnly` refresh cookie. Refresh tokens rotate, and only their hashes are stored. A login lasts up to 6 hours.
- **CAPTCHA:** single-use ALTCHA challenges protect signup, login after repeated failures, and password reset.
- **Password reset:** single-use links sent by email from `no-reply@mail.sca-app.me`.
- **Account deletion:** deactivated accounts can be restored by logging in within 30 days. Deletion is soft (`deleted_timestamp`) until permanent.
- **Verification:** new students are `pending` until verified. They can verify with a school-email OTP, studid SSO, or manual document review. Suspicious cases are flagged for review, and students with repeated denials must contact support. Only `open` accounts can use the main application pages.

Rate limits apply to login, signup, CAPTCHA, password reset, institution search, OTP sending, and studid requests. These limits are per process, in addition to Cloudflare's edge rate limiting.

## AI and Campus Knowledge

### Ollama Setup

With Ollama running on the host, execute from the repository root:

```bash
ollama pull qwen3:4b
ollama create qwen3-direct -f Modelfile.qwen3-direct
ollama list
```

The backend configuration uses `http://host.docker.internal:11434` for Ollama. Ensure the backend container can reach that address; Linux environments may require a host-gateway mapping and suitable host listener configuration.

Set `RAG_ENABLED=true` in `.env` and recreate the backend after changing its environment:

```bash
docker compose up -d --force-recreate backend
```

### Knowledge Processing

Campus knowledge preparation follows this sequence:

```text
Campus source collection
        -> Content filtering
        -> Page chunking
        -> Document normalization and ingestion
        -> Embedding generation
        -> FAISS index creation
```

Document retrieval uses the matching `chunks.json` and `document_index.faiss` files in `services/rag/data/`. To rebuild the document index from prepared chunks:

```bash
python -m services.rag.embed_and_load
```

Run this command in a Python environment with the project dependencies installed. Keep chunk records and index vectors aligned, and restart the backend after replacing retrieval artifacts.

Scrapers in `services/rag/scrapers/` collect WSU courses, faculty, dining, dining hours, clubs, and ShockerSync events. The `sync_*` scripts load the collected data into PostgreSQL.

Semantic event recommendations use a separate `all_events.json` and `events_index.faiss` pair. Recommendation thresholds and date windows are defined in `services/recommender_config.py`; category matching provides the alternate recommendation path.

### Event Classification

The ML Classifier page sends an event title and description to `/ml/predict-event`. The trained model returns category predictions and probabilities. Recommendation ranking also uses ML theme scores alongside semantic similarity and an upcoming-event boost.

Model files are stored in `services/ml/models/`. The category training script is `python -m services.ml.train`; it reads labeled events from `services/rag/data/all_events.json`. Theme training is in `services/ml/train_themes.py`. Retraining replaces model artifacts, so review the evaluation output before using a new model.

## API Endpoints

Interactive request and response schemas are available at `/docs`.

### Campus and Recommendations

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/health` | Liveness probe |
| GET | `/ready` | Readiness probe (checks the database) |
| GET | `/events` | Campus events |
| GET | `/dining` | Dining information |
| GET | `/courses` | Courses; optional `code` and `professor` filters |
| GET | `/professors` | Professor information |
| GET | `/deadlines` | Academic deadlines |
| POST | `/recommendations/events` | Recommendations from supplied interests |
| GET | `/students/{student_id}/interests` | Read saved interests |
| POST | `/students/{student_id}/interests` | Save student interests |
| GET | `/students/{student_id}/recommendations/events` | Recommendations from a saved student profile |
| POST | `/chat` | Natural-language campus questions |
| POST | `/ml/predict-event` | Predict categories for an event title and description |
| POST | `/appointments` | Submit a professor appointment request |
| GET | `/students/{student_id}/appointments` | List a student's appointment requests |
| GET | `/reviews` | App and RateMyProfessors reviews; sort, filter, search and scoring options |
| GET | `/reviews/search` | Find professors, courses, dining and resources to review |
| GET | `/reviews/compare` | Side-by-side professor stats, optionally for one course |
| POST | `/reviews` | Post a review (professor, dining or resource) |
| POST | `/reviews/{review_id}/vote` | Upvote, downvote or clear a vote |

### Accounts and Verification

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/signup` | Create a student account |
| POST | `/login` | Student login |
| POST | `/admin/login` | Administrator login |
| POST | `/refresh` | Renew the access token |
| POST | `/logout` | End the session |
| GET | `/me` | Current user |
| POST | `/me/password` | Change password |
| DELETE | `/me` | Deactivate the account |
| POST | `/password-reset/request` | Email a password reset link |
| POST | `/password-reset/confirm` | Set a new password from a reset link |
| GET | `/captcha/{action}` | Get a CAPTCHA challenge |
| GET | `/institutions` | Search institutions |
| GET | `/institutions/{scorecard_id}` | Institution details |
| GET | `/verification` | Verification status |
| POST | `/verification/otp/send` | Send a school-email code |
| POST | `/verification/otp/check` | Check a school-email code |
| DELETE | `/verification/otp` | Cancel a pending OTP |
| POST | `/verification/studid` | Start studid SSO |
| POST | `/verification/studid/{verification_id}` | Check studid result |
| DELETE | `/verification/studid/{verification_id}` | Cancel studid verification |
| GET | `/verification/studid/return` | studid return page |
| POST | `/verification/manual` | Start manual verification |
| POST | `/verification/manual/document` | Upload a verification document |
| GET | `/admin/verifications` | List manual verifications (admin) |
| GET | `/admin/verifications/{authentication_id}/document` | View a submitted document (admin) |
| POST | `/admin/verifications/{authentication_id}` | Approve or deny (admin) |

### Reviews

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/reviews` | App and RateMyProfessors reviews; sort, filter, search and scoring options |
| GET | `/reviews/options` | Available filter options |
| GET | `/reviews/search` | Find professors, courses, dining and resources to review |
| GET | `/reviews/averages` | Average ratings |
| GET | `/reviews/courses/{course_id}/instructors` | Instructors for a course |
| GET | `/reviews/compare` | Side-by-side professor stats, optionally for one course |
| POST | `/reviews` | Post a review (professor, dining or resource) |
| POST | `/reviews/{review_id}/vote` | Upvote, downvote or clear a vote |

### Student Messaging

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/chats/direct` | Start or reuse a direct conversation |
| POST | `/chats/groups` | Create a group conversation |
| GET | `/chats` | List conversations |
| POST | `/chats/{id}/messages` | Send a message |
| GET | `/chats/{id}/messages` | Message history |
| POST | `/chats/{id}/members` | Add a member (owner only) |
| DELETE | `/chats/{id}/members/me` | Leave a conversation |
| POST | `/chats/{id}/transfer-ownership` | Transfer group ownership |
| POST | `/chats/{id}/socket-ticket` | Get a single-use WebSocket ticket |
| WebSocket | `/chats/{id}/ws` | Real-time message notifications |

Messages are sent through REST. The WebSocket only delivers notifications, after the client sends a one-time ticket that expires after 30 seconds. See the [Student Messaging API](docs/STUDENT_MESSAGING_API.md) for request bodies and responses.

Example requests:

```bash
curl --fail http://localhost:8000/events

curl --fail http://localhost:8000/recommendations/events \
  -H 'Content-Type: application/json' \
  -d '{"interests":["coding","career"]}'

curl --fail http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What events are happening on campus?"}'
```

Chatbot responses include an intent and reply, with structured data or retrieved sources as appropriate.

## Code Quality

Install Python development dependencies in a virtual environment:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
```

Run Python linting, formatting, and configured type analysis:

```bash
ruff check .
ruff format --check .
mypy
complexipy main.py models.py services routers --max-complexity-allowed 15
```

Ruff configuration includes a cyclomatic complexity limit of 10. Keep methods focused, encapsulate business logic in services, and document public interfaces and non-obvious behavior.

Run frontend validation:

```bash
cd frontend
npm ci
npm run lint
npm run format:check
npm run build
```

## Testing

Tests cover campus API responses, authentication, verification, database access, interest management, recommendation ranking, ML predictions, chat routing, retrieval and generation handling, reviews, and student messaging. Unit tests check individual functions; integration tests check API behavior and database reads/writes. Some AI and external-service calls are mocked to keep results repeatable. Run against a seeded, disposable test database with the appropriate `POSTGRES_*` and `JWT_KEY` environment variables.

With the Docker backend running, install the test tools and run the main backend suite:

```bash
docker compose exec backend python -m pip install -r requirements-dev.txt
docker compose exec backend python -m pytest tests -v
```

Or use the shortcut, which runs the backend suite with coverage (60% minimum):

```bash
make test
```

RAG/scraper, ML, and messaging tests also live outside `tests/`. Run them separately, or omit the folder argument to discover all Python tests:

```bash
python -m pytest tests -q
python -m pytest messaging_tests -q
python -m pytest services/rag/tests -q
python -m pytest services/ml -q
```

Run the combined suite with coverage and exported reports:

```bash
python -m pytest -q \
  --cov=main --cov=database --cov=services \
  --cov-report=term-missing \
  --cov-report=xml:coverage.xml \
  --cov-report=html:htmlcov \
  --cov-fail-under=60 \
  --junitxml=test-results.xml
```

### End-to-End and Accessibility Tests

Playwright tests cover the main user journeys (login, navigation, reviews, account deletion) and run axe-core accessibility scans on each page. With the backend and a seeded database running:

```bash
make e2e
```

Results and findings are recorded in [docs/QA_TEST_LOG.md](docs/QA_TEST_LOG.md).

## Security and Data Privacy

- Passwords are stored as Argon2 hashes, and login runs password verification even for unknown usernames to reduce timing differences.
- Refresh tokens, reset tokens, and WebSocket tickets are stored only as hashes.
- Student-verification documents are stored in the database, limited to 5 MiB, and deleted when a review finishes.
- Validation errors do not echo submitted input, to protect personal data.
- Content is soft-deleted with `deleted_timestamp`; permanent account deletion cascades through student records.
- Rate limiting and CAPTCHAs apply in the application, and Cloudflare adds US-only geoblocking, DDoS protection, and edge rate limiting.
- Secrets live only in `.env` or the deployment environment, and Gitleaks scans every push.
- Use synthetic test data and restricted project/database access.

Useful audit commands include:

```bash
pip-audit
bandit -r main.py models.py database.py services routers

# from frontend/:
npm audit
```

## Continuous Integration

GitHub Actions provide:

1. Secret scanning with Gitleaks
2. Python 3.12 environment and dependency setup
3. Ruff linting and formatting checks
4. Mypy type checking
5. Cognitive complexity checks with Complexipy
6. Bandit security analysis and pip-audit dependency auditing
7. PostgreSQL/pgvector service setup, schema migrations, and synthetic seeding
8. Automated tests with a 60% coverage threshold
9. Uploaded test, coverage, and security reports
10. Separate RAG tests for changes under `services/rag/`
11. Conventional PR-title validation
12. Frontend linting, formatting, production build, and `npm audit`
13. A weekly scheduled quality run
14. Dependabot updates

CI logs and reports should be linked from the associated issues and release submission. Enforce required checks through repository branch protection.

## Development Workflow

- Use GitHub Issues for implementation tasks, bugs, test results, security findings, and refactoring work.
- Create `feature/*` or `chore/*` branches for development.
- Use [Conventional Commits 1.0.0](https://www.conventionalcommits.org/en/v1.0.0/) and provide a scope where helpful.
- Link feature and bug-fix PRs to their issues, for example `Closes #42`.
- Require at least one other team member's approval before merging into `main`.
- Follow [Semantic Versioning 2.0.0](https://semver.org/) and maintain an automated changelog or semantic-release history.
- Update setup instructions, architecture diagrams, schema documentation, and tests alongside implementation changes.

Example commit messages:

```text
feat(messaging): add group ownership transfer
fix(auth): rotate refresh tokens on reuse
test(verification): cover OTP abuse limits
ci(security): add dependency auditing
docs(readme): update final prototype setup instructions
```

## Release and Submission Package

The final prototype targets the `v1.0.0-RELEASE` tag on `main` and is deployed at [sca-app.me](https://sca-app.me). The submission includes:

- The live production application with a custom domain and valid SSL/TLS certificates
- The tagged `v1.0.0-RELEASE` release, release history, and a runnable Docker-based artifact (`docker compose up --build`)
- Peer-reviewed changes merged into `main`, with all GitHub Issues closed or triaged
- Reproducible local setup, sanitized environment examples, synthetic seed data, and migration rollback scripts
- Updated README, architecture diagram, schema reference, and developer onboarding guide
- Test evidence: backend, RAG, ML, messaging, browser E2E, and accessibility results, with at least 60% coverage
- Static-analysis metrics, dependency audit results, and OWASP review evidence
- `/health` and `/ready` probes for service monitoring
- A cumulative, Team Lead-reviewed [AI Usage Log](AI_USAGE_LOG.md) recording prompts, generated output, human changes, and validation across the project
- A public showcase pitch and live demonstration at the Engineering Open House

## Contact

- Support and inquiries: support@mail.sca-app.me
- Administration: admin@mail.sca-app.me

## Team
### The Three Musketeers
#### Arpan Dey, Vu Nguyen, Teng Fai Leong
Wichita State University Senior Design Project
