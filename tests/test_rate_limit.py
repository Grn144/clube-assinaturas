# tests/test_rate_limit.py
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.ratelimit import limiter
from app.main import app


@patch("app.api.routes_subscriptions.subscription_service.start_checkout",
       return_value="https://checkout.stripe.com/fake")
def test_checkout_estoura_limite_retorna_429(mock_start):
    limiter.reset()
    payload = {"email": "a@b.com", "plan_id": 1}
    with TestClient(app) as client:
        respostas = [
            client.post("/subscriptions/checkout", json=payload)
            for _ in range(11)
        ]
    assert [r.status_code for r in respostas[:10]] == [200] * 10
    assert respostas[10].status_code == 429
