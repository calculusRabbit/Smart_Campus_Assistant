import pytest
from fastapi.testclient import TestClient

from auth import get_current_user
from database import fetch_all, get_connection
from main import app


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def keep_interests():
    # Preserve the seeded student's original state.
    rows = fetch_all(
        "SELECT interests, account_status, deleted_timestamp FROM students WHERE student_id = 1"
    )
    assert rows, "The test database must contain student ID 1"
    original = rows[0]

    # Ensure the student is eligible for interests operations.
    with get_connection() as connection:
        connection.execute(
            "UPDATE students SET account_status = 'open', "
            "deleted_timestamp = NULL WHERE student_id = 1"
        )

    try:
        yield 1
    finally:
        # Restore the original state even if the test fails.
        with get_connection() as connection:
            connection.execute(
                "UPDATE students SET interests = %s, "
                "account_status = %s, deleted_timestamp = %s "
                "WHERE student_id = 1",
                (
                    original["interests"],
                    original["account_status"],
                    original["deleted_timestamp"],
                ),
            )


@pytest.fixture
def fake_events():
    # a few events so the recommendation tests dont depend on the seed data
    # the category is the first tag, the old matching only knows coding and career
    return [
        {
            "event_id": 1,
            "event_name": "Hack Night",
            "event_date": "2026-10-10",
            "event_time": "6:00 PM",
            "event_location": "Jabara Hall",
            "event_description": "build stuff",
            "event_category": "coding",
            "event_tags": ["coding"],
        },
        {
            "event_id": 2,
            "event_name": "Job Fair",
            "event_date": "2026-10-12",
            "event_time": "10:00 AM",
            "event_location": "RSC",
            "event_description": "meet employers",
            "event_category": "career",
            "event_tags": ["career"],
        },
        {
            "event_id": 3,
            "event_name": "Jazz Concert",
            "event_date": "2026-10-15",
            "event_time": "7:30 PM",
            "event_location": "Wiedemann Hall",
            "event_description": "live music",
            "event_category": "music",
            "event_tags": ["music"],
        },
    ]


@pytest.fixture
def student_user():
    return {
        "student_id": 1,
        "username": "teststudent0",
        "account_status": "open",
        "first_name": "Test",
        "last_names": "Student",
    }


@pytest.fixture
def authenticated_student(student_user):
    previous = app.dependency_overrides.copy()
    app.dependency_overrides[get_current_user] = lambda: student_user
    try:
        yield student_user
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


@pytest.fixture(autouse=True)
def reset_verification_limits():
    from services import rate_limit

    for limiter in (rate_limit.OTP_STUDENT_LIMIT, rate_limit.OTP_RECIPIENT_LIMIT):
        limiter._hits.clear()

    yield
