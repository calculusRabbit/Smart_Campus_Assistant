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
# the backend also runs with COOKIE_SECURE=false here, because webkit (safari) refuses
# Secure cookies on plain http. restarting it also clears the login rate limit counter
e2e-prepare:
	COOKIE_SECURE=false docker compose up -d --force-recreate backend
	until curl -sf http://127.0.0.1:8000/health > /dev/null; do sleep 1; done
	docker compose exec -T db psql -U smartcampus -d smart_campus -c "UPDATE students SET account_status='open' WHERE username='test_student2'; UPDATE students SET account_status='pending' WHERE username='test_student4';"

# all the frontend e2e tests with playwright: chrome, phone size and safari (webkit)
# first time only: cd frontend && npx playwright install webkit
# (backend + seeded db must be running)
e2e: e2e-prepare
	cd frontend && npm run e2e

.PHONY: test unit load e2e e2e-prepare
