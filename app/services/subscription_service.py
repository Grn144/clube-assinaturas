from sqlalchemy.orm import Session

from app.adapters import stripe_gateway
from app.domain.enums import SubscriptionStatus
from app.repositories import subscription_repo


class PlanNotFound(Exception):
    pass


def start_checkout(db: Session, email: str, plan_id: int, gateway=stripe_gateway) -> str:
    plano = subscription_repo.get_plan(db, plan_id)
    if plano is None or not plano.active:
        raise PlanNotFound(str(plan_id))

    customer = subscription_repo.get_or_create_customer(db, email)
    if customer.stripe_customer_id is None:
        customer.stripe_customer_id = gateway.ensure_customer(email)
        db.flush()

    sub = subscription_repo.create_subscription(
        db, customer.id, plano.id, SubscriptionStatus.PENDING
    )

    sessao = gateway.create_checkout_session(
        customer.stripe_customer_id, plano.stripe_price_id, str(sub.id)
    )
    db.commit()
    return sessao.url
