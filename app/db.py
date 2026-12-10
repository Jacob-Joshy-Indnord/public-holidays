"""Database engine and session handling for the Referral Engine (RE-001).

This file owns the SQLAlchemy plumbing shared by the rest of the package. It
has one class and three functions. Base is the declarative base every table
model inherits from. create_db_engine() builds an engine for the configured
URL: PostgreSQL in production, and SQLite for tests, where an in-memory
database is pinned to a single shared connection so all sessions see the same
data. create_schema() creates the tables from the models and is meant for
tests and local development; production uses the SQL files in migrations/.
session_dependency() returns a FastAPI dependency that opens one session per
request and always closes it.
"""

from collections.abc import Iterator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool


class Base(DeclarativeBase):
    pass


def create_db_engine(database_url: str) -> Engine:
    if database_url.startswith("sqlite"):
        options = {"connect_args": {"check_same_thread": False}}
        if database_url in ("sqlite://", "sqlite:///:memory:"):
            options["poolclass"] = StaticPool
        return create_engine(database_url, **options)
    return create_engine(database_url, pool_pre_ping=True)


def create_schema(engine: Engine) -> None:
    from app import models  # noqa: F401  (registers the tables on Base)

    Base.metadata.create_all(engine)


def session_dependency(engine: Engine):
    factory = sessionmaker(bind=engine, expire_on_commit=False)

    def get_session() -> Iterator[Session]:
        with factory() as session:
            yield session

    return get_session
