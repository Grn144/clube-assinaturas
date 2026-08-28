from app.domain.enums import EmailType, SubscriptionStatus
from app.domain.models import Plan
from app.repositories import email_log_repo, processed_event_repo, subscription_repo


def _plano(db):
    p = Plan(name="Mensal", stripe_price_id="price_x", amount_cents=1990,
             currency="brl", interval="month", active=True)
    db.add(p)
    db.flush()
    return p


def test_get_or_create_customer_e_idempotente(db_session):
    c1 = subscription_repo.get_or_create_customer(db_session, "ana@exemplo.com")
    c2 = subscription_repo.get_or_create_customer(db_session, "ana@exemplo.com")
    assert c1.id == c2.id


def test_cria_e_busca_assinatura(db_session):
    plano = _plano(db_session)
    cliente = subscription_repo.get_or_create_customer(db_session, "jo@exemplo.com")
    sub = subscription_repo.create_subscription(
        db_session, cliente.id, plano.id, SubscriptionStatus.PENDING
    )
    assert subscription_repo.get_subscription(db_session, sub.id).id == sub.id


def test_processed_event_marca_e_detecta(db_session):
    assert not processed_event_repo.already_processed(db_session, "evt_1")
    processed_event_repo.mark_processed(db_session, "evt_1", "invoice.paid")
    db_session.flush()
    assert processed_event_repo.already_processed(db_session, "evt_1")


def test_email_log_dedup(db_session):
    cliente = subscription_repo.get_or_create_customer(db_session, "z@exemplo.com")
    assert not email_log_repo.already_sent(db_session, "evt_9", EmailType.WELCOME)
    email_log_repo.record(db_session, cliente.id, EmailType.WELCOME,
                          "z@exemplo.com", "msg_1", "evt_9")
    db_session.flush()
    assert email_log_repo.already_sent(db_session, "evt_9", EmailType.WELCOME)
