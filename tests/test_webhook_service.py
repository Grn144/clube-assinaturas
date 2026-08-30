# tests/test_webhook_service.py
from app.adapters.mailer.fake_mailer import FakeMailer
from app.domain.enums import SubscriptionStatus
from app.domain.models import Plan, Subscription
from app.repositories import subscription_repo
from app.services import webhook_service


def _pending_sub(db):
    plano = Plan(name="Mensal", stripe_price_id="price_1", amount_cents=1990,
                 currency="brl", interval="month", active=True)
    cliente = subscription_repo.get_or_create_customer(db, "ana@exemplo.com")
    db.add(plano)
    db.flush()
    sub = Subscription(customer_id=cliente.id, plan_id=plano.id,
                       stripe_subscription_id="sub_1",
                       status=SubscriptionStatus.PENDING)
    db.add(sub)
    db.flush()
    return sub


def _event(evt_id, evt_type, sub_id="sub_1", client_ref=None):
    obj = {"object": "subscription", "id": sub_id}
    if client_ref is not None:
        obj = {"object": "checkout.session", "subscription": sub_id,
               "client_reference_id": client_ref}
    return {"id": evt_id, "type": evt_type, "data": {"object": obj}}


def test_subscription_created_ativa_e_manda_boas_vindas(db_session):
    sub = _pending_sub(db_session)
    mailer = FakeMailer()
    webhook_service.handle(db_session,
                           _event("evt_1", "customer.subscription.created"), mailer)
    db_session.refresh(sub)
    assert sub.status is SubscriptionStatus.ACTIVE
    assert mailer.sent[0]["subject"] == "Bem-vindo ao clube!"


def test_evento_repetido_nao_reprocessa(db_session):
    _pending_sub(db_session)
    mailer = FakeMailer()
    ev = _event("evt_1", "customer.subscription.created")
    webhook_service.handle(db_session, ev, mailer)
    webhook_service.handle(db_session, ev, mailer)  # mesmo id
    assert len(mailer.sent) == 1


def test_payment_failed_vai_para_past_due(db_session):
    sub = _pending_sub(db_session)
    sub.status = SubscriptionStatus.ACTIVE
    db_session.flush()
    mailer = FakeMailer()
    webhook_service.handle(db_session,
                           _event("evt_2", "invoice.payment_failed"), mailer)
    db_session.refresh(sub)
    assert sub.status is SubscriptionStatus.PAST_DUE
    assert "Falha" in mailer.sent[0]["subject"]


def test_checkout_completed_ativa_por_client_reference_id(db_session):
    plano = Plan(name="Mensal", stripe_price_id="price_2", amount_cents=1990,
                 currency="brl", interval="month", active=True)
    cliente = subscription_repo.get_or_create_customer(db_session, "bia@exemplo.com")
    db_session.add(plano)
    db_session.flush()
    sub = Subscription(customer_id=cliente.id, plan_id=plano.id,
                       stripe_subscription_id=None,
                       status=SubscriptionStatus.PENDING)
    db_session.add(sub)
    db_session.flush()
    sub_id = sub.id

    mailer = FakeMailer()
    ev = _event("evt_3", "checkout.session.completed",
                sub_id="sub_novo", client_ref=str(sub_id))
    webhook_service.handle(db_session, ev, mailer)

    db_session.refresh(sub)
    assert sub.status is SubscriptionStatus.ACTIVE
    assert sub.stripe_subscription_id == "sub_novo"
    assert mailer.sent[0]["subject"] == "Bem-vindo ao clube!"


def test_invoice_paid_em_assinatura_ja_ativa_manda_recibo(db_session):
    sub = _pending_sub(db_session)
    sub.status = SubscriptionStatus.ACTIVE
    db_session.flush()
    mailer = FakeMailer()
    webhook_service.handle(db_session, _event("evt_4", "invoice.paid"), mailer)
    db_session.refresh(sub)
    assert sub.status is SubscriptionStatus.ACTIVE
    assert mailer.sent[0]["subject"] == "Recebemos seu pagamento"


def test_invoice_paid_recupera_past_due_e_manda_recibo(db_session):
    sub = _pending_sub(db_session)
    sub.status = SubscriptionStatus.PAST_DUE
    db_session.flush()
    mailer = FakeMailer()
    webhook_service.handle(db_session, _event("evt_5", "invoice.paid"), mailer)
    db_session.refresh(sub)
    assert sub.status is SubscriptionStatus.ACTIVE
    assert mailer.sent[0]["subject"] == "Recebemos seu pagamento"
    assert mailer.sent[0]["subject"] != "Bem-vindo ao clube!"
