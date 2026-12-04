# shortcuts so we do not have to type the long commands

# backend tests (needs docker), like CI but without the seed step (seed resets the data)
test:
	docker compose run --rm backend sh -c "pip install -q pytest pytest-cov && python -m pytest -q --cov=main --cov=database --cov=services --cov-report=term --cov-fail-under=60"

# frontend unit tests with vitest (no docker needed)
unit:
	cd frontend && npm test

# load and stress test with ab (needs the backend running), saves docs/LOAD_TEST_RESULTS.txt
load:
	./tests/load/load_test.sh

# the seed gives every student a random status, so set the two the e2e tests need
# (open = verified student, pending = not verified yet). needs docker and the seeded db
e2e-prepare:
	docker compose exec -T db psql -U smartcampus -d smart_campus -c "UPDATE students SET account_status='open' WHERE username='test_student2'; UPDATE students SET account_status='pending' WHERE username='test_student4';"

# frontend e2e tests with playwright (backend + seeded db must be running)
e2e: e2e-prepare
	cd frontend && npm run e2e

# same e2e tests in webkit (safari's engine). first time: cd frontend && npx playwright install webkit
# webkit refuses Secure cookies on plain http, so start the backend like this first:
#   COOKIE_SECURE=false docker compose up -d backend
e2e-safari: e2e-prepare
	cd frontend && npm run e2e:safari

.PHONY: test unit load e2e e2e-safari e2e-prepare
