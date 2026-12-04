# AI Usage & Verification Log

**Project Name:** Smart Campus Assistant Platform  
**Team Name:** The Three Musketeers
**Team Member:** Teng Fai Leong  
**Role:** Backend Developer / AI Integration  

---

## Overview & AI Policy Compliance Statement

This repository utilizes Generative AI tools, primarily ChatGPT, in compliance with course AI guidelines. AI tools were used to assist with backend development, PostgreSQL integration, database migrations, Docker configuration, automated testing, CI/CD configuration, recommendation logic refactoring, debugging, and documentation.

All AI-assisted code was manually reviewed before being added to the project. Generated code and configuration were modified when necessary to match the existing project architecture. Changes were validated using Ruff static analysis, pytest automated tests, PostgreSQL migration and rollback testing, Docker execution, browser/API testing, and GitHub Actions CI.

---

## Entry 1: Prototype 1 — PostgreSQL Database Migration & Rollback

* **Date:** September 8 2026
* **Team Member:** Teng Fai Leong
* **Tool Used:** ChatGPT
* **Associated Git Issue:** `#XX` — Implement Prototype 1 backend foundation and PostgreSQL data layer
* **Associated Feature Branch:** `backend-testing`

### Exact Prompt Submitted:

> Original migration prompt was submitted in an earlier ChatGPT conversation. The exact wording should be copied from that conversation before final submission.

### AI Output Summary & Code Generated:

ChatGPT assisted with designing SQL migration scripts for the Prototype 1 PostgreSQL database.

The migration created the following tables:

- `events`
- `courses`
- `professors`
- `dining`
- `deadlines`
- `student_interests`

Two migration files were created:

- `migrations/001_initial_up.sql`
- `migrations/001_initial_down.sql`

The `up` migration creates the Prototype 1 schema, while the `down` migration provides rollback functionality.

### Human Review, Refactoring & Modifications Made:

- Reviewed all table names, columns, primary keys, and data types.
- Confirmed that the migration matched the existing FastAPI database functions.
- Used a separate PostgreSQL test database to avoid modifying the active development database.
- Verified that all six required tables were created.
- Reviewed the rollback file to confirm that all Prototype 1 tables were removed cleanly.

### Verification & Testing Method:

- Executed `001_initial_up.sql` against the `smart_campus_test` PostgreSQL database.
- Verified that all six expected tables were created.
- Executed `001_initial_down.sql`.
- Verified that the tables were successfully removed.
- Migration also executes as part of the GitHub Actions CI workflow.

---

## Entry 2: Prototype 1 — Docker and Development Environment

* **Date:** September 8 2026
* **Team Member:** Teng Fai Leong
* **Tool Used:** ChatGPT
* **Associated Git Issue:** `#XX` — Implement Prototype 1 backend foundation and PostgreSQL data layer
* **Associated Feature Branch:** `backend-testing`

### Exact Prompt Submitted:

> "actually what is docker what how can i use docker"

### AI Output Summary & Code Generated:

ChatGPT assisted with creating and explaining the Docker development environment for the Smart Campus Assistant.

The AI-assisted configuration included:

- `Dockerfile`
- `docker-compose.yml`
- `.env.example`
- `requirements.txt`

The Docker Compose environment contains separate services for:

1. FastAPI backend
2. PostgreSQL database

### Human Review, Refactoring & Modifications Made:

- Reviewed Docker ports and service configuration.
- Configured PostgreSQL environment variables for development.
- Modified `database.py` so database connection settings could be read from environment variables.
- Preserved local PostgreSQL fallback behavior for development outside Docker.
- Confirmed that development credentials were example credentials and not production secrets.
- Validated the Docker Compose configuration before running the full application.

### Verification & Testing Method:

* Ran `docker compose config` to validate the Docker Compose configuration and confirm there were no configuration errors.
* Ran `docker compose up --build` to build and start the FastAPI backend and PostgreSQL database containers.
* Confirmed that both the backend and PostgreSQL services started successfully.
* Opened `http://127.0.0.1:8000/` in the browser and verified that the Smart Campus Assistant frontend loaded correctly.
* Tested the application by sending requests through the Smart Campus Assistant interface.
* Verified the `/events` endpoint and confirmed that event data could be retrieved successfully.
* Verified the `/courses` endpoint and confirmed that course information, including CS 560, could be retrieved successfully.
* Confirmed that the FastAPI backend running inside Docker could successfully communicate with the PostgreSQL database container.
* Verified the API functionality using FastAPI Swagger documentation at `http://127.0.0.1:8000/docs`.

## Entry 3: Prototype 1 — PostgreSQL down script

* **Date:** September 8 2026
* **Team Member:** Arpan Dey
* **Tool Used:** Perplexity
* **Associated Git Issue:** #12 - Create and add PostGres database migration rollback script ('down' script)
* **Associated Feature Branch:** `feature/database`

### Exact Prompt Submitted:

> give me an example of a postgres schema migration rollback
>find any errors or major improvements for the DOWN file and give them to me one by one
>any further errors/major improvements?
>done, anything else?
>done, anything else?
>done, anything further?

### AI Output Summary & Code Generated:

Perplexity gave an example of a migration and rollback in PostGres, and identified errors in the human-written sca_database_v0.2.0_DOWN.sql file and suggested solutions.

### Human Review, Refactoring & Modifications Made:

- Reviewed AI-found errors and matched them to the .sql file.
- Found errors, determined the solution, and matched them to AI solution

### Verification & Testing Method:

- Put corrected script into online SQL syntax checker (RunSQL) and found no errors.
-Ran down script and confirmed all tables were deleted.


---

## Entry 4: Prototype 1 — PostgreSQL dummy data population script

* **Date:** September 10 2026
* **Team Member:** Arpan Dey
* **Tool Used:** Perplexity
* **Associated Git Issue:** #20 - Create and add completed database dummy data populator
* **Associated Feature Branch:** `feature/database`

### Exact Prompt Submitted:

> besides the missing inserts for the remaining tables, is there anything wrong with the dummy data populator? Find any and all errors in the script and explain them, and suggest any major improvements to be made to the code. (Provided python file and schema migration file.)

### AI Output Summary & Code Generated:

Perplexity gave corrections and potential solutions for many issues, including missing inner '()' for function arguments to make arguments sequences, and incorrect corrections like missing indentations.

### Human Review, Refactoring & Modifications Made:

- Reviewed AI-found errors and matched them to the .py file.
- Ignored unnecessary errors and their corrections
- Found errors, determined the solution, and matched them to AI solutions. Not all of them matched; some solutions the AI proposed were excessive and others did not make sense for the database schema. Those were ignored.

### Verification & Testing Method:

- Found no errors in editor. As the script is not yet complete as of the time of writing, it couldn't be run yet.

---


## Entry 5: Learn to Write Unit Test Cases

* Date: September 2026
* Team Member: Vu Nguyen
* Tool Used: GPT-5.6 Sol
* Associated Git Issue: #21 — Test Cases for RAG
* Associated Feature Branch: test/rag-unit-tests

### Exact Prompt Submitted: https://chatgpt.com/share/6aa38942-87d0-83e9-8b04-bf4d971022c6

“what is unit test, what does it look like give me example unit test case”

“what is pytest library”

“so for this code below right here can write test case for function filter_urls like i will have list of url link that have old year and unit test should test which url link suppose to drop bla bla etc”

### AI Output Summary & Code Generated:

ChatGPT was used to help me learn the fundamentals of unit testing and how to use the pytest framework in Python. The AI explained how unit tests provide controlled inputs to individual functions and verify that the returned results match the expected behavior.

ChatGPT also provided example test cases for the RAG data-processing functions, including tests for URL filtering and date-based event filtering. The examples demonstrated how to use Python assert statements and how to structure pytest test functions.

### Human Review, Refactoring & Modifications Made:

* Reviewed the AI-generated examples to understand the pytest syntax before applying them to the project.
* Adapted the example test cases to match the project’s existing RAG functions and expected behavior.
* Manually selected test inputs and expected outputs for URL filtering.
* Added test cases to verify that outdated URLs are removed and current URLs are retained.
* Reviewed Python date utilities such as date.today(), isoformat(), and timedelta() before using them in date-filtering tests.
* Modified AI examples where necessary rather than copying them directly into the project.

### Verification & Testing Method:

* Ran the unit tests using pytest.
* Verified that current-year URLs were retained by the URL filtering function.
* Tested outdated URLs to verify the expected filtering behavior and identify cases not handled by the existing implementation.
* Tested the event date-filtering function with current and older dates.
* Reviewed failed tests to distinguish between incorrect test expectations and issues in the implementation.
* Manually reviewed the final test cases to confirm that each test represented the intended behavior of the RAG pipeline.

---


## Entry 6: Prototype 2 - Automated tests for the backend API and database

* **Date:** October 8 2026
* **Team Member:** Vu Nguyen
* **Tool Used:** Claude (Claude Code)
* **Associated Git Issue:** `#55` - Test results: backend API and database tests
* **Associated Feature Branch:** `feature/tests-api-database` (PR #54)

### Shared conversation:

* https://chatgpt.com/share/6ac86677-2100-83ea-acfd-d6cf9a4025e9


### AI Output Summary & Code Generated:

ChatGPT help me write pytest tests for the FastAPI backend and the database functions:  They check the status code and response shape of every endpoind

### Human Review, Refactoring & Modifications Made:

* Read the tests file by file and asked for explanations of fixtures, `conftest.py`, `monkeypatch` and `assert` until I understood them.

### Verification & Testing Method:

* Ran `docker compose exec backend python -m pytest -v --cov` against the seeded PostgreSQL database: 98 tests passed, 84% coverage (target 60%).
* The tests run in GitHub Actions (`CI / lint-and-test`) on PR #54, and the check passed.
* Test log and coverage numbers are posted in Issue `#57`.


## Entry 7: Prototype 2 - Fixing and improving DB schema, DOWN script, and dummy data populator

* **Date:** September 8, 2026 (started chat)
* **Team Member:** Arpan Dey
* **Tool Used:** Perplexity
* **Associated Git Issue:** #11, #12, #20, #34
* **Associated Feature Branch:** `feature/dabase`

## Exact prompt submitted
> besides the missing inserts for the remaining tables, is there anything wrong with the dummy data populator? Find any and all errors in the script and explain them, and suggest any major improvements to be made to the code. (initial prompt)

### Shared conversation:
* [https://www.perplexity.ai/search/6aba9d07-3074-4955-a6d9-da4c6ec235bd](https://www.perplexity.ai/search/6aba9d07-3074-4955-a6d9-da4c6ec235bd)


### AI Output Summary & Code Generated:

Perplexity reviewed my code for various errors, and gave those errors and suggested corrections and improvements.

### Human Review, Refactoring & Modifications Made:

* Read the errors and decided which mattered, evaluated solutions, and implemented them. Did cross-research using the web to verify solutions and find better ones.

### Verification & Testing Method:

* Checked using linters (Ruff, Supabase, etc).
* Implemented and pushed to Supabase (dev environment), and checked for errors and inspected tables and data.

---

## Entry 8: Prototype 2 - Configuring and improving Docker setup

* **Date:** September 10, 2026 (started chat)
* **Team Member:** Arpan Dey
* **Tool Used:** Perplexity
* **Associated Git Issue:** 35
* **Associated Feature Branch:** `main` (various branches used to merge)

## Exact prompt submitted
> update the docker-compose.yml file to suit the project. Note: backend is fastapi, frontend is react, database is postgres. if any supporting files are needed, tell me (initial prompt)

### Shared conversation:

*[ https://www.perplexity.ai/search/2a000a10-ac22-4d18-97e2-c8b29706b83f](https://www.perplexity.ai/search/2a000a10-ac22-4d18-97e2-c8b29706b83f)


### AI Output Summary & Code Generated:

Perplexity improved the robustness of my Docker configuration files and generated corresponding Dockerfiles and .dockerignore files for the backend and frontend after further prompting. 

### Human Review, Refactoring & Modifications Made:

* Read through docker files and asked Perplexity about the configurations, looked up sections on the web, and implemented docker file and ran test and build commands to confirm setup was working. 

### Verification & Testing Method:

* Ran test and build commands to confirm setup was working
* Troubleshooted resource consumption (time and RAM) by setting RAG_ENABLED to False

---

## Entry 9: Prototype 2 - Configuring and improving CI workflows

* **Date:** October 7, 2026 (started chat)
* **Team Member:** Arpan Dey
* **Tool Used:** Perplexity
* **Associated Git Issue:** #45, #48
* **Associated Feature Branch:** `main` (various branches used to merge)

## Exact prompt submitted
> Help me complete the implementations of linting, static code analysis, CI/CD, security secret scanning, etc for this repository according to the requirements (up to prototype 2) in the deliverables.

Repo tree: (note: the python files related to data like seed.py and database.py are temporary and can be ignored, the actual DB schema is there, called sca-database_v0.3.0.sql)
<repository \tree in markdown format>
(initial prompt)

### Shared conversation:

*[https://www.perplexity.ai/search/5e7ee750-24d9-4f54-aea2-27ab4ca853a2](https://www.perplexity.ai/search/5e7ee750-24d9-4f54-aea2-27ab4ca853a2)


### AI Output Summary & Code Generated:

Perplexity suggested improvements to the current Ruff setup, suggested MyPy, frontend tsc CI workflows, and a quality CI workflow.

### Human Review, Refactoring & Modifications Made:

* Read through configuration .yml files and looked up sections, and asked Perplexity to explain its decisions. Made changes for robustness based on recommendations and defaults from the web.

### Verification & Testing Method:

* Compared CI configuration files to defaults
* Implemented CIs locally and tested if they could identify errors and went away as expected, then implemented workflows and did the same.

---

## Entry 10: Prototype 2 - Backend and RAG Integration, Event Routing, Automated Testing, and CI/CD Improvements

* **Date:** September–October 2026
* **Team Member:** Teng Fai Leong
* **Tool Used:** ChatGPT
* **Associated Git Issue:** Not specified
* **Associated Feature Branch:** `fix/prototype2-live-integration`

### Exact Prompt Submitted:

> Original prompts were submitted across multiple ChatGPT conversations. Exact prompt wording and conversation links should be added before final submission.

### AI Output Summary & Code Generated:

ChatGPT assisted with backend development, RAG integration, campus event scraping, chatbot event routing, automated testing, and CI/CD improvements for Prototype 2.

The AI provided implementation guidance, code examples, debugging suggestions, terminal commands, and explanations of test results.

The AI-assisted work included:

- **Backend and RAG Integration:**
  - Assisted with integrating the FastAPI backend with the local Ollama language model and RAG pipeline.
  - Helped review document retrieval, embeddings, and response generation.
  - Suggested debugging steps to improve retrieval reliability and response handling.

- **Campus Event Scraping:**
  - Helped identify issues with extracting event information from the Wichita State University calendar.
  - Suggested improvements to BeautifulSoup HTML parsing and event location extraction.
  - Assisted with creating regression tests for the scraper.

- **Chatbot Event Routing:**
  - Suggested implementing an `is_event_listing_request()` helper function.
  - Helped modify the event-routing logic in `main.py`.
  - Improved the chatbot's ability to distinguish general event-listing requests from questions about specific events.
  - Allowed specific event questions to reach the RAG pipeline instead of returning a general list of upcoming events.

- **Automated Testing and Coverage:**
  - Suggested pytest and pytest-cov commands for testing inside Docker.
  - Explained test coverage results and warnings.
  - Assisted with generating JUnit XML, coverage XML, and HTML reports.

- **GitHub Actions CI/CD:**
  - Assisted with updating `.github/workflows/ci.yml`.
  - Suggested enforcing the minimum 60% code coverage requirement.
  - Helped configure automated test reporting and artifact uploads.
  - Assisted with YAML formatting and workflow debugging.

- **Git and Collaboration:**
  - Explained Git commands for reviewing changes, comparing branches, and preparing commits.
  - Assisted with pull request descriptions and interpreting CI results.
  - Helped avoid committing unrelated frontend changes.

### Human Review, Refactoring & Modifications Made:

- Reviewed AI-generated suggestions before implementing changes in the existing FastAPI backend.
- Modified the RAG integration and chatbot routing logic to match the project's architecture.
- Updated event scraping logic to correctly extract event locations from the WSU calendar.
- Added the `is_event_listing_request()` helper function to distinguish general event requests from specific event questions.
- Added regression tests for the updated event scraper.
- Updated the GitHub Actions workflow while preserving the team's existing CI configuration.
- Configured pytest coverage enforcement and automated report generation.
- Reviewed YAML formatting, Git differences, and staged files before committing changes.
- Manually executed suggested terminal commands and verified the results.
- Reviewed AI recommendations rather than automatically accepting generated solutions.

### Verification & Testing Method:

- Tested the FastAPI `/chat` endpoint and confirmed successful backend responses.
- Verified that the RAG pipeline could answer questions using retrieved Wichita State University event information.
- Compared extracted event information against the official WSU calendar.
- Ran automated regression tests to verify scraper behavior.
- Tested the `is_event_listing_request()` helper function using the following inputs:
  - "Show me upcoming events" → `True`
  - "What events are happening?" → `True`
  - "What is the Love Data Week event about?" → `False`
  - "Where is the Cabaret event held?" → `False`
- Sent a live request to `/chat` asking about Love Data Week and confirmed:
  - HTTP status `200`.
  - Intent classified as `rag`.
  - Response included an explanation of Love Data Week.
  - Five relevant WSU calendar sources were retrieved.
- Ran automated backend tests using pytest inside Docker.
- Confirmed that **41 tests passed with 0 failures**.
- Measured **62.15% total code coverage**, exceeding the required 60% threshold.
- Generated the following test and coverage reports:
  - `test-results.xml`
  - `coverage.xml`
  - `htmlcov/`
- Reviewed a non-failing Starlette deprecation warning.
- Validated the GitHub Actions workflow YAML syntax.
- Confirmed that the GitHub Actions `lint-and-test` workflow completed successfully.
- Verified that test and coverage report artifacts were uploaded successfully.
- Confirmed that the CI workflow enforces the 60% minimum coverage requirement.

**Relevant Commit:** `b20f570` — Improve event question routing and automate CI coverage reports

**Repository:** https://github.com/calculusRabbit/Smart_Campus_Assistant

---


## Entry 11: Prototype 3 - Various application updates, including authentication, verification, improvements, and bug fixes

* **Date:** October 13
* **Team Member:** Arpan Dey
* **Tool Used:** Perplexity
* **Associated Git Issue:** mainly #95
* * **Associated Feature Branch:** feat/backend-updates

### Exact Prompt Submitted:

> Initial prompt: This is the current repository.
Note, there are open pull requests to: fix version numbers in docker-compose.yml, add dependabot.yml and quality.yml, and update ci.yml (two open PRs for ci.yml).

My main goals right now: build as much of the backend and DB as possible feature-wise, fulfil as many requirements from Prototypes 1 and 2 (particularly: ensure CVE dependency scanning and establish secure user authentication workflows, and PII protection and soft deletes) + whatever's possible for prototype 3, and documentation (user stores/workflows and also a diagram of these, developer onboard/setup guides, etc). My immediate goal is to complete the requirement "Secure user authentication workflows (JWT, OAuth2, session handling) with secret key encryption.".

give me an overview of the backend files (i don't work on frontend, but will do the minimal work required for users to access backend features), and how to implement the entire auth process as outlined in the final report, along with the basics/beginnings of the code to do it (and specify exact filenames and everything).

### AI Output Summary & Code Generated:

- Perplexity generated updates to current files and new files for authentication and verification, mainly to the backend and minimal changes to the frontend to support features. I found services I wanted to use and gave them to Perplexity to analyse the suitability for the app.

### Shared conversation:

*[https://www.perplexity.ai/search/2db3a30c-415d-4f6f-9a50-fbf136df70de](https://www.perplexity.ai/search/2db3a30c-415d-4f6f-9a50-fbf136df70de)

### Human Review, Refactoring & Modifications Made:

- Reviewed the AI-generated suggestions before implementing changes in the existing application
- Cross-referenced with documnentation and forum posts I could find online
- Rejected many design choices and gave it preferred alternatives instead

### Verification & Testing Method:

- Reviewed linting, formatting, and type checking in VSCode to make sure no problems were detected
- Tested using CI/CD workflows - not all checks passed, currently troubleshooting and fixing 


---


## Entry 12: Prototype 3 - React Router, each page gets its own URL

* **Date:** November 2026
* **Team Member:** Vu Nguyen
* **Tool Used:** Claude (2 free accounts) and ChatGPT (1 free account), free versions run out of tokens fast
* **Associated Pull Request:** #93
* **Associated Feature Branch:** `feature/router`

### Exact Prompt Submitted:

> “but what really different the current we have and using different url like that, benefit, or why we should”

> “oh what public, protected and fallback”

> “Clean URLs … what does it mean”

> “yea im trying to make my code whole project look like real production app, real software engineer, are we still on right track?”

### AI Output Summary & Code Generated:

- Explained routing, public/protected/fallback routes and clean URLs vs hash URLs
- Generated the `react-router-dom` setup in `main.jsx` and `App.jsx`, plus a 404 page

### Human Review, Refactoring & Modifications Made:

- Decided the page URLs myself before any code
- Kept the pages unchanged, only `App.jsx` and `main.jsx` changed
- Fixed the merge conflicts with the ML Classifier and Appointments pages

### Verification & Testing Method:

- Clicked through every URL in the browser (refresh, back button, fake URL)
- Prettier, ESLint and `vite build` pass
- Checked the other open PRs for conflicts with the router


---


## Entry 13: Prototype 3 - E2E tests and accessibility scan

* **Date:** November 2026
* **Team Member:** Vu Nguyen
* **Tool Used:** Claude (2 free accounts) and ChatGPT (1 free account), free versions run out of tokens fast
* **Associated Git Issues:** #99, #100, #101, #102
* **Associated Pull Request:** #105
* **Associated Feature Branch:** `feature/e2e-tests`

### Exact Prompt Submitted:

> “what even e2e test”

> “here my unit test for back end, does it look good, i just tried test each function for now, not sure is that suppose to be test look like”

> “that enough and test look good automatically and production for those backend test?”

> “is this one easy/simple?” (about the WCAG 2.1 AA accessibility audit)

> “these should we get data from backend?” (about the test login helper)

> “Avout makefile i dont get you”

### AI Output Summary & Code Generated:

- Explained what E2E tests are and what WCAG A/AA means
- Generated the Playwright tests, the axe-core scan, `docs/QA_TEST_LOG.md` and the `Makefile`

### Human Review, Refactoring & Modifications Made:

- Picked which user flows to test and read each test
- Made Issues #99 to #102 for the QA log and the bugs
- Removed the seed step from the `Makefile` because it resets the database

### Verification & Testing Method:

- `npm run e2e`: 18 passed
- `make test`: 210 backend tests passed, 75% coverage (60% needed)
- Terminal output is in `docs/QA_TEST_LOG.md`


---


## Entry 14: Prototype 4 - authentication and verification updates, and other various backend changes

* **Date:** November 27
* **Team Member:** Arpan Dey
* **Tool Used:** Perplexity
* **Associated Git Issue:** mainly #95
* * **Associated Feature Branch:** feat/backend-updates

### Exact Prompt Submitted:

> Initial prompt: "SSO returns no student (empty or member only)Manual verification." I've removed the letters-only rule.

Follow up: ensure that SSO not returning student affiliation only restricts them to manual verification IF the email is flagged, otherwise allow OTP verification as well.

I've attached an updated digest. Suggest any remaining corrections for registration, verification, and sign-in processes.

services\verification_service.py:392: error: Returning Any from function declared to return "int"  [no-any-return]

Also, I'd like to clean up the repository and numbering for migrations/ - can I safely remove 001_initial_*.sql and replace them with the contents of sca_database_v0.4.0_*.sql? And renumber 002_professor_appointments_*.sql to be 003_professor_appointments_*.sql and so on? Would it be suitable to combine some of the auth/verification files as well?

### AI Output Summary & Code Generated:

- Perplexity generated updates to current files and new files for authentication and verification, mainly to the backend and minimal changes to the frontend to support features. I found services I wanted to use and gave them to Perplexity to analyse the suitability for the app.

### Shared conversation:

*[https://www.perplexity.ai/session/5c314421-1c7e-4be2-9aab-35936d59f194](https://www.perplexity.ai/session/5c314421-1c7e-4be2-9aab-35936d59f194)

### Human Review, Refactoring & Modifications Made:

- Reviewed the AI-generated suggestions before implementing changes in the existing application
- Cross-referenced with documnentation and forum posts I could find online
- Rejected many design choices and gave it preferred alternatives instead

### Verification & Testing Method:

- Reviewed linting, formatting, and type checking in VSCode to make sure no problems were detected
- Tested code using local commands synced to CI/CD config (like pyproject.toml)
- Ran docker build and tested application features manually
- Tested using CI/CD workflows in GitHub Actions 


---


## Entry 15: Prototype 4 - authentication and verification bug fixes, finalisation, Cloudflare/Mailjet config, and RMP integration

* **Date:** Dec 1
* **Team Member:** Arpan Dey
* **Tool Used:** Perplexity
* **Associated Git Issue:** 120, 121, 122, 123, 124, 125
* * **Associated Feature Branch:** feat/backend-updates, feature/RMP-integration

### Exact Prompt Submitted:

> Initial prompt: I've attached a current digest of my repository branch, please suggest any corrections to it for authentication and verification (including fixing below errors). For now, don't focus on cloud deployment.

Also, I'd like you to help me quickly fix/implement:
- Logins surviving refresh and lasting longer than 15 minutes (say 6 hours): try to do a proper fix for this
- Add password resets and a password change option in profile settings
- Remove the use of personal email. It serves no real purpose in the application (CMIIW), so just remove it - you may edit the existing .sql files directly instead of a new migration file. Use username for login, and if we provide a passwordless option using OTP then it'll be using the .edu email
- login lockout: show captcha after every 3 failures or rate limit failures using email/IP, or both, whichever is easier

For every change, give the file path respective to the repo root and the before/after snippets of the change (for new code or code deletions, just after or before/function name respectively is fine). Explain your changes below every change.

Some background: the Smart Campus Assistant URL is sca-app.me (not deployed to it yet, but email addresses are configured in mailjet and forwarding configured via cloudflare, and they're working). Hosting is planned to be Oracle Cloud free tier


$ cat ../test_commands.txt | bash
All checks passed!
10 files reformatted, 47 files left unchanged
scripts\review.py:38: error: Returning Any from function declared to return "bytes"  [no-any-return]
scripts\review.py:49: error: Returning Any from function declared to return "str"  [no-any-return]
Found 2 errors in 1 file (checked 22 source files)
[main]  INFO    profile include tests: None
[main]  INFO    profile exclude tests: None
[main]  INFO    cli include tests: None
[main]  INFO    cli exclude tests: None
[main]  INFO    running on Python 3.14.0
Run started:2026-12-03 20:39:34.414486+00:00

...

### AI Output Summary & Code Generated:

- Perplexity generated updates to current files and new files for authentication and verification, mainly to the backend and minimal changes to the frontend to support features. I found services I wanted to use and gave them to Perplexity to analyse the suitability for the app.

### Shared conversation:

*[https://www.perplexity.ai/session/be93e8c6-2974-441f-bc3c-ffd2bf60e0ec](https://www.perplexity.ai/session/be93e8c6-2974-441f-bc3c-ffd2bf60e0ec)

### Human Review, Refactoring & Modifications Made:

- Reviewed the AI-generated suggestions before implementing changes in the existing application
- Cross-referenced with documnentation and forum posts I could find online
- Rejected many design choices and gave it preferred alternatives instead

### Verification & Testing Method:

- Reviewed linting, formatting, and type checking in VSCode to make sure no problems were detected
- Tested code using local commands synced to CI/CD config (like pyproject.toml)
- Ran docker build and tested application features manually
- Tested using CI/CD workflows in GitHub Actions 


---


## Entry 16: Prototype 4 - finalise RNP integration and troubleshoot bugs

* **Date:** Dec 3
* **Team Member:** Arpan Dey
* **Tool Used:** Perplexity
* **Associated Git Issue:** 130
* * **Associated Feature Branch:** feature/RMP-integration

### Exact Prompt Submitted:

> Initial prompt: This is my current repo branch, I'd like to expand the reviews feature and integrate reviews from RateMyProfessors into the app.

Please scan the digest carefully and give changes with before/after code snippets (with before being exactly the existing code snippet, no changes, not even formatting). Explain the change below the snippets. Give the file path relative to the repo root before the snippets

...

### AI Output Summary & Code Generated:

- Perplexity generated updates to current files and new files for authentication and verification, mainly to the backend and minimal changes to the frontend to support features. I found services I wanted to use and gave them to Perplexity to analyse the suitability for the app.

### Shared conversation:

*[https://www.perplexity.ai/session/e761f9ec-bd58-43c9-bf9e-1b34e3a0a842](https://www.perplexity.ai/session/e761f9ec-bd58-43c9-bf9e-1b34e3a0a842)

### Human Review, Refactoring & Modifications Made:

- Reviewed the AI-generated suggestions before implementing changes in the existing application
- Cross-referenced with documnentation and forum posts I could find online
- Rejected many design choices and gave it preferred alternatives instead

### Verification & Testing Method:

- Reviewed linting, formatting, and type checking in VSCode to make sure no problems were detected
- Tested code using local commands synced to CI/CD config (like pyproject.toml)
- Ran docker build and tested application features manually
- Tested using CI/CD workflows in GitHub Actions 


---


## Entry 17: Prototype 4 - update wiki for database schema and README

* **Date:** Dec 3
* **Team Member:** Arpan Dey
* **Tool Used:** Perplexity
* **Associated Git Issue:** N/A
* * **Associated Feature Branch:** docs/update-readme

### Exact Prompt Submitted:

> Initial prompt: I've attached the current repo digest and the out-of-date wiki schema. In the same style, conventions, etc as the existing schema wiki page, please update it to include all the current tables and make it reflect any changes to existing tables as well. give me the final markdown code

### AI Output Summary & Code Generated:

- Perplexity generated the final README.md and the Wiki MD file 

### Shared conversation:

*[https://www.perplexity.ai/session/136f24f6-cc95-40ab-bec0-ff7a13456aac](https://www.perplexity.ai/session/136f24f6-cc95-40ab-bec0-ff7a13456aac)

### Human Review, Refactoring & Modifications Made:

- Read through markdown files and made changes where needed, cross-referenced with repo

### Verification & Testing Method:

- Cross-referenced with existing code 


---


## Entry 18: Prototype 4 - logo generation

* **Date:** Dec 3
* **Team Member:** Arpan Dey
* **Tool Used:** Gemini
* **Associated Git Issue:** N/A
* * **Associated Feature Branch:** docs/RMP-integration

### Exact Prompt Submitted:

> Initial prompt: generate a logo (modern-style) for this webapp (smart campus assistant, url is sca-app.me), I've attached the repo digest
> 
### AI Output Summary & Code Generated:

- Gemini generated several logo files

### Shared conversation:

*[https://share.gemini.google/2xQpjFITbyP8](https://share.gemini.google/2xQpjFITbyP8)

### Human Review, Refactoring & Modifications Made:

- Looked through logos and asked for better ones with adjustments

### Verification & Testing Method:

- None


---

## Entry 14: Prototype 4 - Final validation tests

* **Date:** December 2026
* **Team Member:** Vu Nguyen
* **Tool Used:** Claude (2 free accounts) and ChatGPT (1 free account), free versions run out of tokens fast so i have to use 3 accounts

* **Associated Feature Branch:** `test/prototype-4-validation`

### Prompt Summary:

> “keyboard only test mean i try use whole page without mouse right? what should i check

> “we only test on chrome sofar, can we somehow test on other browser like safari since a lot of user have iphone ipad macos”

> “how playwright test phone size, is it actually running on phone or just smaller browse”

> “unsupported webkit channel, what is this error, is it because i use old channel chrome, can we just use same channel so i dont need to rwrite whole thing"


### AI Output Summary & Code Generated:

- Added unit tests for the class schedule, theme selection and API helpers.
- Updated Playwright tests for login, verification, password recovery, keyboard navigation and appointment requests.
- Added phone-size and Safari test configurations.
- Added health/readiness tests, migration rollback checks and a load/stress test script.
- Added documentation for the first load test run.

### Human Review, Refactoring & Modifications Made:

- I chose which kinds of tests to add. I skipped security attack tests because they are too big for this project.
- I decided that `make e2e` should run Chrome, phone size and Safari together, so the separate Safari command was removed.
- Two old verification tests were outdated after the auth PR changed the redirect rules (unverified students go to /verification). I had them rewritten to match.
- The appointment test picks a random date and time on each run, because the backend rejects the same professor, date and time twice (409).
- I checked that the new tests fail when the code is broken on purpose (API helpers, appointments).

### Verification & Testing Method:

- `make test`: 521 backend tests passed, 71.24% coverage (60% needed).
- `make unit`: the unit tests pass. The password rules tests from the sign up checklist are included in the count (38 total).
- Load test (`make load`): 0 errors in 20 runs, results saved in `docs/LOAD_TEST_RESULTS.txt`.
- Safari (webkit) checks pass on the auth, reviews, password, appointments and sign up accessibility tests.


---


## Entry 19: Prototype 4 - Frontend redesign, themes, calendar dashboard and group chat

* **Date:** November - December 2026
* **Team Member:** Vu Nguyen
* **Tool Used:** Claude and ChatGPT (free accounts, they run out of tokens fast so I used 3)
* **Associated Pull Requests:** #116, #118
* **Associated Feature Branches:** `feature/frontend-redesign`, `feature/group-chat-ui`

### Exact Prompt Submitted:

> “I would like to change our font whole whole weebsite, how can i do it, i coundnt find in config, where i can find that parameter or have to be donwload different library”

> “Theming: it has its own CSS, so I'd have to override it to follow your 3 themes (light, dark, color-blind). Dark mode with a library calendar is where it usually looks off. is it easy to overwrite?”

> “yea try use full calendar to see then and also remove/add dropdown, do we have any built in calendar in CSS or Javascript”

> “hmm how about we make side bar a bit smaller, and make front text of calendar smaller what do you think, i will change my number to see”

> “CSS should i use by text or reference from like famous popular modern color nuymber that i get from website?”

> “do research pls give me all CSS modern color make my website look super modern and nice"

### AI Output Summary & Code Generated:

- The AI wrote the three themes (light, dark, Color-safe) using shared CSS color variables.
- It restyled the login, sign up, profile, verification, top bar, dashboard, reviews, professor and appointments pages.
- It added a FullCalendar week view for the class schedule on the dashboard, and moved the nav links into one dropdown.
- It generated the basic group chat page (list, search, messages).
- It switched the font to Roboto Mono and renamed the theme to "Color-safe".

### Human Review, Refactoring & Modifications Made:

- Picked the colors from the Radix Colors palette and added a comment in the code saying where they came from.
- Wanted the new look to stay close to the old layout, so I tried a few sidebar and calendar sizes until it looked right.
- Decided the calendar only shows weekdays and the menu goes in a dropdown.
- Read the code again before each commit and asked for simpler parts when I did not understand them.
- Asked Fai first to make sure nobody was already building group chat.
- Picked the name "Color-safe" myself.
- AI generated group chat front end but look not nice in layout, i kinda used facebook messgener idea layout to use on our frontend group chat, check each feat group chat frontend such as seen message, scroll down, etc

### Verification & Testing Method:

- Opened the app in my browser and went through every page in light, dark and Color-safe mode. I clicked all the buttons, the menu, the calendar, the group chat and the forms, and tried to break them.
- Ran the axe accessibility scan on all pages in all 3 themes.
- Added an e2e test for the calendar.
- Prettier, ESLint and `vite build` pass in CI.


---


## Entry 20: Prototype 4 - Student Messaging and WebSocket Backend Integration

* **Date:** December 2026
* **Team Member:** Teng Fai Leong
* **Tool Used:** ChatGPT
* **Associated Git Issue:** Not specified
* **Associated Feature Branch:** `feature/student-messaging`

### Prompt Summary:

The development process involved multiple ChatGPT conversations.

The following points summarize the requests rather than reproduce exact prompts:

- Implement secure student-to-student messaging.
- Support direct conversations and group chats.
- Integrate real-time messaging with the existing FastAPI backend.
- Restrict conversations to eligible students within the same university.
- Implement conversation membership and group management.
- Test the messaging backend without affecting existing development databases.
- Resolve linting, formatting, typing and regression test failures.

### AI Output Summary & Code Generated:

ChatGPT assisted with the design and implementation of the student messaging backend.

The AI-assisted work included:

- REST API endpoints for direct conversations and group chats.
- Message creation and message history retrieval.
- Conversation membership and group ownership management.
- WebSocket integration for real-time message delivery.
- Short-lived WebSocket authentication tickets.
- Student account and university eligibility checks.
- Conversation-level authorization.
- Database migrations for messaging and socket tickets.
- FastAPI router registration.
- Automated messaging tests.
- API documentation for frontend integration.

ChatGPT also provided PowerShell commands, Docker testing scripts, SQL queries and debugging explanations.

### Human Review, Refactoring & Modifications Made:

- Executed implementation and verification commands locally.
- Used a separate Git worktree to protect unrelated project changes.
- Adapted messaging functionality to the existing database and authentication architecture.
- Updated migration numbering to avoid conflicts with other backend migrations.
- Corrected MyPy errors involving optional database results and return types.
- Verified that messaging authorization checks remained in place.
- Reviewed terminal output and Git changes during implementation.
- Coordinated backend functionality with the existing group chat frontend development.

### Verification & Testing Method:

- Executed messaging tests using pytest.
- Verified Ruff linting and formatting.
- Verified MyPy type checking.
- Tested messaging functionality using isolated PostgreSQL environments.
- Verified database migration compatibility.
- Included messaging tests in the final backend regression suite.

The final automatic grouping branch regression included the existing messaging functionality and completed with 551 passed tests and 37 passed subtests.

---

## Entry 21: Prototype 4 - Automatic Course-Based Study Groups

* **Date:** December 2026
* **Team Member:** Teng Fai Leong
* **Tool Used:** ChatGPT
* **Associated Git Issue:** Not specified
* **Associated Feature Branch:** `feature/automatic-course-grouping`
* **Associated Commit:** `3812878960dde78b77ff516d4e2244e6e8074c16`

### Prompt Summary:

The following is a summary of requests submitted during development:

- Automatically connect students who share interests in the same course.
- Integrate automatic study groups with the existing student messaging system.
- Require explicit student consent before automatic grouping.
- Prevent duplicate groups and unauthorized cross-university membership.
- Allow students to leave and explicitly rejoin automatic study groups.
- Complete the automatic grouping backend before the final presentation.
- Defer chat notifications until a later development phase.

### AI Output Summary & Code Generated:

ChatGPT assisted with designing and implementing the automatic course-based study group backend.

The implementation included:

- Student grouping preferences.
- Student course interest management.
- Exact course ID matching.
- University-specific eligibility checks.
- Automatic group creation when at least two eligible students share a course interest.
- Automatic messaging conversation creation.
- Group membership synchronization.
- Persistent course-level leave and rejoin preferences.
- Protection against duplicate group creation.
- Restrictions on manual invitations and ownership transfers for system-managed groups.
- Integration with existing REST and WebSocket messaging authorization.

The AI-assisted implementation introduced the following files:

- `migrations/012_course_study_groups_UP.sql`
- `migrations/012_course_study_groups_DOWN.sql`
- `services/course_grouping.py`
- `services/course_group_membership.py`
- `routers/course_groups.py`
- `tests/test_course_grouping.py`

Existing files were also updated:

- `main.py`
- `routers/chat.py`
- `services/chat_service.py`
- `docker-compose.yml`
- `.github/workflows/ci.yml`

Migration 012 introduced three database tables:

- `student_course_grouping_preferences`
- `student_course_interests`
- `course_study_groups`

The backend exposes eight new REST API endpoints for managing grouping preferences, course interests and automatic study group membership.

### Human Review, Refactoring & Modifications Made:

- Selected automatic course grouping as the immediate development priority.
- Deferred chat notifications to avoid expanding the implementation scope before the presentation.
- Executed development commands in a dedicated feature worktree.
- Used isolated PostgreSQL databases and fictional student records for testing.
- Verified matching rules for eligible and ineligible students.
- Strengthened database constraints and migration rollback safeguards during development.
- Preserved existing student messaging authorization requirements.
- Verified that students who leave automatic groups are not immediately added back by synchronization.
- Reviewed Git status and test output throughout implementation.

### Verification & Testing Method:

- Verified automatic grouping database constraints.
- Tested database migration and rollback behavior.
- Executed 14 functional tests.
- Executed 8 HTTP API tests.
- All 22 automatic grouping tests passed.
- Verified automatic group creation and duplicate prevention.
- Verified consent requirements and university restrictions.
- Verified leave, rejoin and membership revocation behavior.
- Verified that automatic group chats reject unauthorized access.
- Verified Ruff linting, Ruff formatting, MyPy, Complexipy and Bandit checks.

Dedicated concurrent-request stress testing and frontend integration remain outstanding.

---

## Entry 22: Prototype 4 - Backend Regression Testing, Debugging and Quality Assurance

* **Date:** December 4, 2026
* **Team Member:** Teng Fai Leong
* **Tool Used:** ChatGPT
* **Associated Git Issue:** Not specified
* **Associated Feature Branch:** `feature/automatic-course-grouping`
* **Associated Commit:** `3812878`

### Prompt Summary:

ChatGPT was provided with terminal output, failed test reports and relevant source code during regression testing.

The requests focused on:

- Diagnosing failed backend regression tests.
- Correcting messaging test mocks after automatic grouping integration.
- Preserving production authorization checks.
- Resolving a read-only filesystem failure in the RAG scraper test.
- Repeating the complete backend regression suite.
- Verifying coverage against the project's minimum requirement.

### AI Output Summary & Code Generated:

ChatGPT assisted with creating isolated Docker-based regression testing scripts.

The testing environment used:

- Python 3.12.
- PostgreSQL 16 with pgvector.
- A disposable PostgreSQL container.
- Temporary test credentials.
- Existing backend Docker images.
- An isolated Python test dependency volume.
- Pytest and pytest-cov.
- JUnit XML and coverage XML reports.

The first complete automatic grouping regression identified four failures:

1. `test_regular_member_cannot_invite_students`
2. `test_member_can_leave_group`
3. `test_socket_ticket_has_correct_claims`
4. `test_main_saves_and_merges_events`

The three messaging failures were related to outdated mock database responses following the introduction of additional authorization and automatic group lookup queries.

The scraper failure was caused by the test attempting to write to a read-only Docker workspace.

ChatGPT assisted with correcting the messaging mock response sequences and isolating the scraper test using its temporary directory fixture.

The corrected test files were:

- `messaging_tests/test_student_messaging.py`
- `services/rag/tests/scrapers/test_scraper.py`

### Human Review, Refactoring & Modifications Made:

- Executed the regression scripts locally.
- Inspected failure messages and provided test output for diagnosis.
- Created backups before applying test corrections.
- Preserved the original test assertions.
- Retained production messaging authorization checks.
- Verified that the scraper test used a temporary writable directory.
- Executed targeted tests before repeating the complete regression.
- Verified that existing Docker containers and Git changes were preserved.
- Confirmed that the disposable regression database was removed after testing.

### Verification & Testing Method:

All four corrected regression tests passed in 2.54 seconds.

The final complete backend regression produced the following results:

| Verification Item | Result |
| --- | --- |
| Database migrations | 12 passed |
| Database tables | 45 |
| Automatic grouping tests | 22 passed |
| Backend regression tests | 551 passed |
| Subtests | 37 passed |
| Failures | 0 |
| Errors | 0 |
| Skipped | 0 |
| Total coverage | 67.72% |
| Line coverage | 70.30% |
| Branch coverage | 58.66% |
| Required total coverage | 60% |
| Regression execution time | 95.64 seconds |

Automatic grouping component coverage:

| Component | Coverage |
| --- | --- |
| Course grouping API router | 95% |
| Course grouping service | 94% |
| Group membership service | 86% |
| Chat authorization service | 94% |

The final regression completed successfully with exit code 0.

These results represent local backend testing and do not independently establish production deployment readiness.

---

## Entry 23: Prototype 4 - API Documentation, GitHub Delivery and Final AI Usage Reporting

* **Date:** December 4, 2026
* **Team Member:** Teng Fai Leong
* **Tool Used:** ChatGPT
* **Associated Git Issue:** Not specified
* **Associated Feature Branch:** `feature/automatic-course-grouping`
* **Associated Commit:** `3812878960dde78b77ff516d4e2244e6e8074c16`

### Exact Prompt Submitted:

> can you update my AI_USAGE_LOG

Additional requests concerning API documentation, GitHub delivery and pull request preparation were submitted throughout the development process.

### AI Output Summary & Code Generated:

ChatGPT assisted with preparing the automatic grouping API documentation, Git staging commands, commit message, pull request description and AI usage log entries.

The API documentation was created at:

`docs/AUTOMATIC_COURSE_GROUPING_API.md`

The documentation covers:

- Automatic study group functionality.
- Student eligibility and consent requirements.
- Course matching rules.
- Database migration requirements.
- REST API endpoints.
- Example API requests and responses.
- Group membership management.
- Messaging integration.
- Security and consistency safeguards.
- Backend testing results.
- Demonstration workflow.
- Current implementation limitations.

ChatGPT also assisted with summarizing development activities and verification results for the project's AI usage reporting requirements.

### Human Review, Refactoring & Modifications Made:

- Executed documentation and Git commands locally.
- Verified the correct feature branch before committing.
- Staged only the 14 expected implementation and documentation files.
- Verified staged changes using Git whitespace checks.
- Executed the Git commit and push commands.
- Verified that the local and remote commit hashes matched.
- Confirmed that the feature worktree was clean after delivery.
- Preserved existing team contributions when preparing the AI usage log.

### Verification & Testing Method:

The automatic grouping feature was successfully committed and uploaded to GitHub.

Commit details:

- Branch: `feature/automatic-course-grouping`
- Commit: `3812878960dde78b77ff516d4e2244e6e8074c16`
- Commit message: `feat: implement automatic course-based student study groups`
- Files changed: 14
- Lines added: 1,934
- Local and remote commit verification: Passed

GitHub feature branch:

https://github.com/calculusRabbit/Smart_Campus_Assistant/tree/feature/automatic-course-grouping

GitHub commit:

https://github.com/calculusRabbit/Smart_Campus_Assistant/commit/3812878960dde78b77ff516d4e2244e6e8074c16

### Current Limitations and Outstanding Work:

- GitHub pull request approval and final CI results have not yet been verified.
- Frontend integration requires further coordination.
- Dedicated concurrent-request stress testing remains outstanding.
- Production deployment verification remains outstanding.
- Chat notifications were deferred.
- Original prompts and shared conversation links should be added where available.
- The updated AI usage entries require final team review and certification.

---

## Audit Certification
I certify as Team Lead that all entries above accurately represent AI usage within this project phase, all prompts have been recorded, and all code has been validated by human review and automated testing.

**Team Lead Signature:** *Arpan Dey* — **Date:** December 3, 2026
