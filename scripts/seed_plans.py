# scripts/seed_plans.py
# Cria os planos base. Idempotente: nao duplica se o price_id ja existir.
from sqlalchemy import select

from app.db import SessionLocal
from app.domain.models import Plan

PLANOS = [
    {
        "name": "Mensal",
        "stripe_price_id": "price_TROQUE_MENSAL",
        "amount_cents": 1990,
        "currency": "brl",
        "interval": "month",
    },
    {
        "name": "Anual",
        "stripe_price_id": "price_TROQUE_ANUAL",
        "amount_cents": 19900,
        "currency": "brl",
        "interval": "year",
    },
]


def main():
    with SessionLocal() as db:
        for p in PLANOS:
            existe = db.scalar(
                select(Plan).where(Plan.stripe_price_id == p["stripe_price_id"])
            )
            if existe is None:
                db.add(Plan(active=True, **p))
        db.commit()
    print("Seed concluido.")


if __name__ == "__main__":
    main()
