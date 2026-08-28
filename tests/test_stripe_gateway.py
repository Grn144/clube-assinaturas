from unittest.mock import MagicMock, patch

from app.adapters import stripe_gateway


@patch("app.adapters.stripe_gateway.stripe.checkout.Session.create")
def test_create_checkout_session(mock_create):
    mock_create.return_value = MagicMock(id="cs_1", url="https://stripe/cs_1")
    sess = stripe_gateway.create_checkout_session("cus_1", "price_1", "42")
    assert sess.id == "cs_1"
    assert sess.url == "https://stripe/cs_1"
    # client_reference_id precisa ir no payload para ligar ao nosso registro local
    assert mock_create.call_args.kwargs["client_reference_id"] == "42"


@patch("app.adapters.stripe_gateway.stripe.Webhook.construct_event")
def test_construct_event_delega_verificacao(mock_construct):
    mock_construct.return_value = {"id": "evt_1", "type": "invoice.paid"}
    ev = stripe_gateway.construct_event(b"{}", "assinatura")
    assert ev["id"] == "evt_1"
