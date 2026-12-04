from fastapi.testclient import TestClient

import main
from main import app

client = TestClient(app)


def test_health_says_ok():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_says_ready_when_the_database_works():
    response = client.get("/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_ready_gives_503_when_the_database_is_down(monkeypatch):
    def broken_connection():
        raise ConnectionError("database is down")

    monkeypatch.setattr(main, "get_connection", broken_connection)

    response = client.get("/ready")

    assert response.status_code == 503
    assert response.json() == {"detail": "database unreachable"}
