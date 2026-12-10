"""Shared pytest fixtures for the Referral Engine backend tests (RE-001).

This file prepares an isolated environment for every test. It has these
functions: settings() returns a Settings object with a test-only session
secret and link base URL; engine() creates a fresh in-memory SQLite database
with the schema applied, so no test sees another test's rows; session_factory()
returns a session maker bound to that engine; db_session() yields one open
session and closes it afterwards; client() builds the FastAPI application
against the same database and wraps it in a TestClient; and auth_headers()
returns a helper that issues a valid signed session token for a given user id
as an Authorization header.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.db import create_db_engine, create_schema

TEST_SESSION_SECRET = "test-only-session-secret-not-for-production-use"
TEST_LINK_BASE_URL = "https://app.example.test"


@pytest.fixture
def settings():
    return Settings(
        database_url="sqlite://",
        session_secret=TEST_SESSION_SECRET,
        referral_link_base_url=TEST_LINK_BASE_URL,
    )


@pytest.fixture
def engine(settings):
    engine = create_db_engine(settings.database_url)
    create_schema(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(engine):
    return sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture
def db_session(session_factory):
    with session_factory() as session:
        yield session


@pytest.fixture
def client(settings, engine):
    from app.main import create_app

    return TestClient(create_app(settings=settings, engine=engine))


@pytest.fixture
def auth_headers(settings):
    from app.auth import issue_session_token

    def _headers(user_id):
        token = issue_session_token(user_id, settings.session_secret)
        return {"Authorization": f"Bearer {token}"}

    return _headers
