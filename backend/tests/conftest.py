from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.app.config import Settings
from backend.app.main import create_app


@pytest.fixture
def app(tmp_path):
    """A fresh demo household with the real (lazy) Voice Guard."""
    settings = Settings.from_env()
    application = create_app(settings, db_path=tmp_path / "stelly.db")
    yield application


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def db(app):
    return app.state.db
