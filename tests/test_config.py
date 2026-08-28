# tests/test_config.py
from app.config import Settings


def test_settings_lidas_do_ambiente(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost/db")
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_x")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_x")
    monkeypatch.setenv("STRIPE_PUBLISHABLE_KEY", "pk_test_x")
    monkeypatch.setenv("RESEND_API_KEY", "re_x")
    monkeypatch.setenv("RESEND_FROM", "clube@exemplo.com")
    monkeypatch.setenv("CHECKOUT_SUCCESS_URL", "http://localhost/ok")
    monkeypatch.setenv("CHECKOUT_CANCEL_URL", "http://localhost/cancel")
    monkeypatch.setenv("ALLOWED_ORIGINS", '["http://localhost:3000"]')

    s = Settings()

    assert s.stripe_secret_key == "sk_test_x"
    assert s.allowed_origins == ["http://localhost:3000"]
