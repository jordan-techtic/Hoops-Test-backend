"""JWT middleware helper tests."""

from app.middleware.jwt import decode_bearer_token, extract_bearer_token


def test_extract_bearer_token() -> None:
    """Bearer prefix is parsed correctly."""
    assert extract_bearer_token("Bearer abc.def.ghi") == "abc.def.ghi"
    assert extract_bearer_token("Basic x") is None


def test_decode_bearer_token_invalid_returns_none(settings_from_env, monkeypatch) -> None:
    """Invalid bearer tokens do not crash middleware helpers."""
    monkeypatch.setenv("JWT_SECRET", "unit-test-secret")
    assert decode_bearer_token("Bearer not-valid") is None