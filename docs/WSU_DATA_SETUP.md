# WSU Academic and Event Data Setup

## Overview

These utilities populate the Smart Campus Assistant with
official Wichita State University academic information
and current ShockerSync event recommendations.

Supported academic departments:

- School of Computing
- Electrical and Computer Engineering
- Mechanical Engineering
- Aerospace Engineering
- Biomedical Engineering

## Prerequisites

- Docker Desktop
- Configured local .env file
- Applied database migrations
- Internet access to WSU websites and ShockerSync
- Internet access to download the embedding model if not cached

## Start the application

```powershell
docker compose up -d --build
docker compose ps
```

## 1. Preview academic data

Replace YOUR_DATABASE with your configured POSTGRES_DB value.

```powershell
docker compose exec -T -e APP_ENV=development backend python -m scripts.bootstrap_wsu_data --database YOUR_DATABASE
```

Preview mode fetches and validates academic records
without importing them.

## 2. Import courses and instructors

```powershell
docker compose exec -T -e APP_ENV=development backend python -m scripts.bootstrap_wsu_data --database YOUR_DATABASE --apply
```

The bootstrap imports schema-compatible courses and faculty
using the existing synchronization services.

Existing course and faculty records are skipped.

Students must have an appropriate College of Engineering
enrolment to access school-filtered academic information.

The bootstrap does not create accounts, change enrolments,
reset databases or modify existing passwords.

## 3. Preview current ShockerSync events

```powershell
docker compose exec -T backend python -m scripts.refresh_wsu_events
```

The refresh utility:

- Retrieves current events from the official ShockerSync API.
- Accepts public, approved events.
- Excludes closed and expired events.
- Converts timestamps to Wichita local time.
- Generates normalized 384-dimensional embeddings.
- Rebuilds and validates the FAISS event index.
- Tests sample student interests.

Preview mode does not replace existing event files.

## 4. Apply refreshed event data

Use this procedure only in a local development environment.

Stop the backend to avoid concurrent reads during replacement.

```powershell
docker compose stop backend
```

Create a backup of both event files before applying changes.
For a development setup with the repository mounted at /app,
the following commands back up the host files:

```powershell
$backup = Join-Path $env:TEMP ("sca-events-" + (Get-Date -Format "yyyyMMdd-HHmmss"))
New-Item -ItemType Directory -Path $backup -Force
Copy-Item services/rag/data/all_events.json $backup
Copy-Item services/rag/data/events_index.faiss $backup
```

Run the refresh in a temporary container with the repository
mounted at /app:

```powershell
docker compose run --rm --no-deps -v "${PWD}:/app" backend python -m scripts.refresh_wsu_events --apply
```

If the refresh fails, restore both files from the backup
before starting the backend.

```powershell
docker compose up -d backend
```

The backend reloads the refreshed recommendation engine
when the next recommendation request is received.

If the normal backend does not mount the repository at /app,
rebuild its image to include the refreshed host files:

```powershell
docker compose up -d --build backend
```

## 5. Verify functionality

- Check the course and instructor pages.
- Verify student enrolment and school filtering.
- Ask the chatbot about upcoming campus events.
- Test personalized event recommendations.
- Verify ShockerSync event links.

## Limitations

- Only schema-compatible catalog courses are imported.
- Course offerings and teaching assignments are not imported.
- Academic imports use separate transactions.
- A failed later import may leave earlier records committed.
- Existing academic records are not refreshed or deleted.
- Event refresh updates the FAISS recommendation dataset,
  not the PostgreSQL events table or general SQL event APIs.
- Recommendations depend on available events and relevance.
- Some interests may legitimately return no matches.
- Official website or API changes may affect compatibility.
- The event refresh is manual, not automatically scheduled.

## Validation status

- Ruff lint and formatting passed.
- MyPy passed.
- Bandit found no issues in the two new utilities.
- Live ShockerSync refresh and FAISS integrity were verified
  using the development backend.
- Local complexity verification was blocked by Windows
  Application Control and remains pending.
- Fresh-database bootstrap testing remains pending.
- Full frontend integration and regression testing remain pending.

## Repository hygiene

Do not commit:

- .env files or credentials
- Local database volumes
- Temporary backups
- Locally refreshed all_events.json or events_index.faiss files
- Unrelated temporary files

Generate current event data locally when needed.