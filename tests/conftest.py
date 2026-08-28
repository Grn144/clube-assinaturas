# tests/conftest.py
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db import Base
import app.domain.models  # noqa: F401  (registra as tabelas na metadata)


@pytest.fixture
def db_session():
    # Banco em memoria novo por teste: os servicos chamam commit(), entao
    # nao da pra compartilhar transacao entre testes.
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    db = Session(engine, expire_on_commit=False)
    try:
        yield db
    finally:
        db.close()
        engine.dispose()
