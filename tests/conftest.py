"""
Pytest fixtures: use a temporary DB for tests so we never touch the real local DB.
"""

import tempfile
import pytest


@pytest.fixture(autouse=True)
def temp_db(monkeypatch):
    """Point the app DB at a temp file for the duration of each test."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    monkeypatch.setattr("ai_trader.db.DB_PATH", path)
    yield path
