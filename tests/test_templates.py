from app.domain.enums import EmailType
from app.emails.templates import render


def test_boas_vindas_menciona_plano():
    assunto, html = render(EmailType.WELCOME, plan_name="Mensal")
    assert "Mensal" in html
    assert assunto


def test_recibo_mostra_valor_formatado():
    _assunto, html = render(EmailType.RECEIPT, plan_name="Anual",
                            amount_cents=1990, currency="brl")
    assert "19,90" in html
