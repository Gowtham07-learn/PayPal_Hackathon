import pytest

from app.core.config import Settings


@pytest.mark.parametrize("scheme", ["postgres://", "postgresql://"])
def test_hosted_postgres_url_works_with_sqlalchemy(scheme):
    from sqlalchemy import create_engine

    settings = Settings(_env_file=None, database_url=scheme + "user:password@db:5432/arena")
    assert settings.sqlalchemy_database_url == "postgresql+pg8000://user:password@db:5432/arena"
    engine = create_engine(settings.sqlalchemy_database_url)
    assert engine.dialect.driver == "pg8000"
    engine.dispose()


def test_sqlite_url_is_preserved():
    settings = Settings(_env_file=None, database_url="sqlite:///./arena.db")
    assert settings.sqlalchemy_database_url == "sqlite:///./arena.db"
