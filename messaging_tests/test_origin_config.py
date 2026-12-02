"""Tests for shared REST and WebSocket origin configuration."""

import pytest

from services.origin_config import get_allowed_origins


def test_default_development_origins(monkeypatch):
    monkeypatch.delenv("FRONTEND_ORIGIN", raising=False)

    assert get_allowed_origins() == (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    )


@pytest.mark.parametrize(
    "configured",
    [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
)
def test_explicit_default_origins(monkeypatch, configured):
    monkeypatch.setenv("FRONTEND_ORIGIN", configured)

    assert get_allowed_origins() == (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    )


@pytest.mark.parametrize(
    "configured",
    [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
)
def test_custom_development_port(monkeypatch, configured):
    monkeypatch.setenv("FRONTEND_ORIGIN", configured)

    assert get_allowed_origins() == (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    )


def test_production_origin_excludes_localhost(monkeypatch):
    monkeypatch.setenv(
        "FRONTEND_ORIGIN",
        "https://campus.example.com",
    )

    assert get_allowed_origins() == ("https://campus.example.com",)


def test_production_origin_with_custom_port(monkeypatch):
    monkeypatch.setenv(
        "FRONTEND_ORIGIN",
        "https://campus.example.com:8443",
    )

    assert get_allowed_origins() == ("https://campus.example.com:8443",)


@pytest.mark.parametrize(
    "configured",
    [
        "",
        "*",
        "null",
        "https://*.example.com",
        "campus.example.com",
        "ftp://campus.example.com",
        "https://campus.example.com/",
        "https://campus.example.com/chat",
        "https://campus.example.com?test=1",
        "https://campus.example.com#fragment",
        "https://user:password@campus.example.com",
        "https://campus.example.com:0",
        "https://campus.example.com:99999",
        "https://campus.example.com:invalid",
        "https://campus.example.com ",
        "https://",
    ],
)
def test_invalid_origin_configuration(monkeypatch, configured):
    monkeypatch.setenv("FRONTEND_ORIGIN", configured)

    with pytest.raises(ValueError):
        get_allowed_origins()
