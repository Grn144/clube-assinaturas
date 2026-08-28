from types import SimpleNamespace

import pytest

from app.domain.enums import SubscriptionStatus
from app.domain.models import Plan
from app.repositories import subscription_repo
from app.services import subscription_service


class GatewayFake:
    def ensure_customer(self, email):
        return "cus_fake"

    def create_checkout_session(self, customer_id, price_id, client_reference_id):
        self.ref = client_reference_id
        return SimpleNamespace(id="cs_1", url="https://stripe/cs_1")


def test_start_checkout_cria_pending_e_retorna_url(db_session):
    plano = Plan(name="Mensal", stripe_price_id="price_1", amount_cents=1990,
                 currency="brl", interval="month", active=True)
    db_session.add(plano)
    db_session.flush()

    gw = GatewayFake()
    url = subscription_service.start_checkout(
        db_session, "ana@exemplo.com", plano.id, gateway=gw
    )

    assert url == "https://stripe/cs_1"
    cliente = subscription_repo.get_or_create_customer(db_session, "ana@exemplo.com")
    assert cliente.stripe_customer_id == "cus_fake"
    # o client_reference_id precisa ser o id da assinatura local
    sub = subscription_repo.get_subscription(db_session, int(gw.ref))
    assert sub.status is SubscriptionStatus.PENDING


def test_start_checkout_plano_inexistente(db_session):
    with pytest.raises(subscription_service.PlanNotFound):
        subscription_service.start_checkout(db_session, "ana@exemplo.com", 999,
                                            gateway=GatewayFake())
