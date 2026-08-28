# tests/test_db.py
from sqlalchemy import text

from app.db import SessionLocal


def test_sessao_executa_query_simples():
    with SessionLocal() as db:
        assert db.execute(text("select 1")).scalar() == 1
