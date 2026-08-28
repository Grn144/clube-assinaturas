# tests/test_models.py
from datetime import datetime

from sqlalchemy import text

from app.domain.enums import SubscriptionStatus
from app.domain.models import Customer, Plan, Subscription


def test_cria_assinatura_pending(db_session):
    plan = Plan(name="Mensal", stripe_price_id="price_1", amount_cents=1990,
                currency="brl", interval="month", active=True)
    customer = Customer(email="ana@exemplo.com", stripe_customer_id="cus_1")
    db_session.add_all([plan, customer])
    db_session.flush()

    sub = Subscription(customer_id=customer.id, plan_id=plan.id,
                       status=SubscriptionStatus.PENDING)
    db_session.add(sub)
    db_session.flush()

    assert sub.id is not None
    assert sub.status is SubscriptionStatus.PENDING
    db_session.refresh(customer)
    assert isinstance(customer.created_at, datetime)

    raw = db_session.execute(
        text("select status from subscriptions where id = :i"), {"i": sub.id}
    ).scalar()
    assert raw == "pending"
