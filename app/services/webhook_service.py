# app/services/webhook_service.py
from sqlalchemy.orm import Session

from app.adapters import stripe_gateway
from app.adapters.mailer.base import Mailer
from app.domain.enums import EmailType, SubscriptionStatus
from app.domain.models import Subscription
from app.domain.state_machine import InvalidTransition, apply_transition
from app.emails import templates
from app.repositories import email_log_repo, processed_event_repo, subscription_repo

EVENT_TARGET: dict[str, SubscriptionStatus] = {
    "checkout.session.completed": SubscriptionStatus.ACTIVE,
    "customer.subscription.created": SubscriptionStatus.ACTIVE,
    "invoice.paid": SubscriptionStatus.ACTIVE,
    "invoice.payment_failed": SubscriptionStatus.PAST_DUE,
    "customer.subscription.deleted": SubscriptionStatus.CANCELED,
}


def _email_type_for(
    event_type: str, previous: SubscriptionStatus, target: SubscriptionStatus
) -> EmailType | None:
    # boas-vindas so na primeira ativacao (pending -> active)
    if target is SubscriptionStatus.ACTIVE and previous is SubscriptionStatus.PENDING:
        return EmailType.WELCOME
    # invoice.paid ativando: recorrente OU recuperacao de past_due -> recibo
    if event_type == "invoice.paid" and target is SubscriptionStatus.ACTIVE:
        return EmailType.RECEIPT
    if target is SubscriptionStatus.PAST_DUE:
        return EmailType.PAYMENT_FAILED
    if target is SubscriptionStatus.CANCELED:
        return EmailType.CANCELED
    return None


def _find_subscription(db: Session, event: dict) -> Subscription | None:
    ref = stripe_gateway.client_reference_from_event(event)
    if ref is not None:
        sub = subscription_repo.get_subscription(db, int(ref))
        if sub is not None:
            return sub
    stripe_sub_id = stripe_gateway.subscription_id_from_event(event)
    if stripe_sub_id is None:
        return None
    return subscription_repo.get_by_stripe_subscription_id(db, stripe_sub_id)


def handle(db: Session, event: dict, mailer: Mailer) -> None:
    event_id = event["id"]
    event_type = event["type"]

    if processed_event_repo.already_processed(db, event_id):
        return

    target = EVENT_TARGET.get(event_type)
    if target is None:
        # evento que nao nos interessa: marca como visto e sai
        processed_event_repo.mark_processed(db, event_id, event_type)
        db.commit()
        return

    sub = _find_subscription(db, event)
    if sub is None:
        processed_event_repo.mark_processed(db, event_id, event_type)
        db.commit()
        return

    previous = sub.status
    try:
        sub.status = apply_transition(previous, target)
    except InvalidTransition:
        # estado atrasado/fora de ordem: nao corrompe, so registra o evento
        processed_event_repo.mark_processed(db, event_id, event_type)
        db.commit()
        return

    # liga o id da Stripe no primeiro evento que o traz
    stripe_sub_id = stripe_gateway.subscription_id_from_event(event)
    if stripe_sub_id and sub.stripe_subscription_id is None:
        sub.stripe_subscription_id = stripe_sub_id

    processed_event_repo.mark_processed(db, event_id, event_type)
    db.commit()

    email_type = _email_type_for(event_type, previous, sub.status)
    if email_type is None:
        return
    if email_log_repo.already_sent(db, event_id, email_type):
        return

    plano = subscription_repo.get_plan(db, sub.plan_id)
    assunto, html = templates.render(
        email_type, plano.name, plano.amount_cents, plano.currency
    )
    to = sub.customer.email
    msg_id = mailer.send(to, assunto, html)
    email_log_repo.record(db, sub.customer_id, email_type, to, msg_id, event_id)
    db.commit()
