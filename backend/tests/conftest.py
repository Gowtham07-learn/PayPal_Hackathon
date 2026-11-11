from __future__ import annotations

import os

os.environ.setdefault("AI_PROVIDER", "fixture")
os.environ.setdefault(
    "INTENT_HMAC_SECRET", "test-only-hmac-secret-at-least-32-characters-long"
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.security import ai_rate_limiter  # noqa: E402
from app.database.seed import seed_database  # noqa: E402
from app.database.session import get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.domain import Base  # noqa: E402


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    with TestingSessionLocal() as db:
        seed_database(db)
        yield db


@pytest.fixture()
def client(db_session: Session) -> TestClient:
    ai_rate_limiter.reset()
    app = create_app()

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
