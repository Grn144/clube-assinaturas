# tests/test_webhook_integration.py
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


@patch("app.api.routes_webhooks._processar")
def test_webhook_valido_agenda_processamento(mock_proc, db_session):
    ev = {"id": "evt_1", "type": "customer.subscription.created",
          "data": {"object": {"object": "subscription", "id": "sub_1"}}}
    with patch("app.api.routes_webhooks.stripe_gateway.construct_event",
               return_value=ev):
        with TestClient(app) as client:
            r = client.post("/webhooks/stripe", content=b"{}",
                            headers={"Stripe-Signature": "ok"})
    assert r.status_code == 200
    mock_proc.assert_called_once()
