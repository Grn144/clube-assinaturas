from app.domain.enums import EmailType


def _reais(amount_cents: int, currency: str) -> str:
    valor = f"{amount_cents / 100:.2f}".replace(".", ",")
    return f"{currency.upper()} {valor}"


def render(
    email_type: EmailType,
    plan_name: str,
    amount_cents: int = 0,
    currency: str = "brl",
) -> tuple[str, str]:
    if email_type is EmailType.WELCOME:
        return (
            "Bem-vindo ao clube!",
            f"<p>Sua assinatura do plano <strong>{plan_name}</strong> está ativa. "
            f"Obrigado por entrar no clube.</p>",
        )
    if email_type is EmailType.RECEIPT:
        return (
            "Recebemos seu pagamento",
            f"<p>Pagamento do plano <strong>{plan_name}</strong> no valor de "
            f"{_reais(amount_cents, currency)} confirmado.</p>",
        )
    if email_type is EmailType.PAYMENT_FAILED:
        return (
            "Falha no pagamento da sua assinatura",
            f"<p>Não conseguimos cobrar o plano <strong>{plan_name}</strong>. "
            f"Atualize sua forma de pagamento para não perder o acesso.</p>",
        )
    # EmailType.CANCELED
    return (
        "Sua assinatura foi cancelada",
        f"<p>O plano <strong>{plan_name}</strong> foi cancelado. "
        f"Sentiremos sua falta.</p>",
    )
