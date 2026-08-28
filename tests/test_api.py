from unittest.mock import patch

from fastapi.testclient import TestClient

from app.adapters.mailer.fake_mailer import FakeMailer
from app.db import get_db
from app.domain.models import Plan
from app.main import app, get_mailer

_fake_mailer = FakeMailer()


def _override_db(db_session):
    def _dep():
        yield db_session
    return _dep


def test_health_ok():
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}


def test_lista_planos(db_session):
    db_session.add(Plan(name="Mensal", stripe_price_id="price_1", amount_cents=1990,
                        currency="brl", interval="month", active=True))
    db_session.flush()
    app.dependency_overrides[get_db] = _override_db(db_session)
    with TestClient(app) as client:
        dados = client.get("/plans").json()
    app.dependency_overrides.clear()
    assert dados[0]["name"] == "Mensal"


def test_webhook_assinatura_invalida_retorna_400(db_session):
    app.dependency_overrides[get_db] = _override_db(db_session)
    with patch("app.api.routes_webhooks.stripe_gateway.construct_event",
               side_effect=ValueError("assinatura invalida")):
        with TestClient(app) as client:
            r = client.post("/webhooks/stripe", content=b"{}",
                            headers={"Stripe-Signature": "x"})
    app.dependency_overrides.clear()
    assert r.status_code == 400
