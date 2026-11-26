import os
import tempfile
from pathlib import Path

# Configure BEFORE importing the app: the engine is built at import time.
_TMP = tempfile.mkdtemp(prefix="themis-tests-")
os.environ.update(
    ENVIRONMENT="test",
    DATABASE_URL=f"sqlite:///{Path(_TMP, 'test.db').as_posix()}",
    JWT_SECRET="test-secret-test-secret-test-secret-123",
    RATE_LIMIT_ENABLED="false",
    ADMIN_EMAIL="root-admin@themis-tests.com",
    ADMIN_PASSWORD="AdminPass123",
    START_WINDOW_MINUTES="100000",  # let tests start a session scheduled days ahead
    OPENAI_API_KEY="",
    SEED_DEMO_DATA="false",
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
