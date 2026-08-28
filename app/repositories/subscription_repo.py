from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import SubscriptionStatus
from app.domain.models import Customer, Plan, Subscription


def get_plan(db: Session, plan_id: int) -> Plan | None:
    return db.get(Plan, plan_id)


def list_active_plans(db: Session) -> list[Plan]:
    return list(db.scalars(select(Plan).where(Plan.active.is_(True))))


def get_or_create_customer(db: Session, email: str) -> Customer:
    customer = db.scalar(select(Customer).where(Customer.email == email))
    if customer is None:
        customer = Customer(email=email)
        db.add(customer)
        db.flush()
    return customer


def create_subscription(
    db: Session, customer_id: int, plan_id: int, status: SubscriptionStatus
) -> Subscription:
    sub = Subscription(customer_id=customer_id, plan_id=plan_id, status=status)
    db.add(sub)
    db.flush()
    return sub


def get_subscription(db: Session, sub_id: int) -> Subscription | None:
    return db.get(Subscription, sub_id)


def get_by_stripe_subscription_id(db: Session, stripe_sub_id: str) -> Subscription | None:
    return db.scalar(
        select(Subscription).where(Subscription.stripe_subscription_id == stripe_sub_id)
    )
