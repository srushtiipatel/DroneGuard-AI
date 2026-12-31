import pytest

@pytest.fixture(autouse=True)
def no_real_api(monkeypatch):
    """Tests must never use a real key, even if your terminal has one set."""
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
