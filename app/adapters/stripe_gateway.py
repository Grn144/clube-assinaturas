from dataclasses import dataclass

import stripe

from app.config import get_settings

_settings = get_settings()
stripe.api_key = _settings.stripe_secret_key


@dataclass
class CheckoutSession:
    id: str
    url: str


def ensure_customer(email: str) -> str:
    existentes = stripe.Customer.list(email=email, limit=1).data
    if existentes:
        return existentes[0].id
    return stripe.Customer.create(email=email).id


def create_checkout_session(
    customer_id: str, price_id: str, client_reference_id: str
) -> CheckoutSession:
    sess = stripe.checkout.Session.create(
        mode="subscription",
        customer=customer_id,
        line_items=[{"price": price_id, "quantity": 1}],
        client_reference_id=client_reference_id,
        success_url=_settings.checkout_success_url,
        cancel_url=_settings.checkout_cancel_url,
    )
    return CheckoutSession(id=sess.id, url=sess.url)


def construct_event(payload: bytes, sig_header: str) -> stripe.Event:
    # Propaga SignatureVerificationError de proposito: a rota traduz para 400.
    return stripe.Webhook.construct_event(
        payload, sig_header, _settings.stripe_webhook_secret
    )


def subscription_id_from_event(event) -> str | None:
    obj = event["data"]["object"]
    if obj.get("object") == "subscription":
        return obj.get("id")
    return obj.get("subscription")  # checkout.session e invoice trazem aqui


def client_reference_from_event(event) -> str | None:
    return event["data"]["object"].get("client_reference_id")
