# app/api/routes_webhooks.py
from fastapi import APIRouter, BackgroundTasks, Header, HTTPException, Request

from app.adapters import stripe_gateway
from app.db import SessionLocal
from app.services import webhook_service

router = APIRouter()


def _processar(event: dict):
    with SessionLocal() as db:
        from app.main import get_mailer  # import tardio evita ciclo

        webhook_service.handle(db, event, get_mailer())


@router.post("/webhooks/stripe")
async def receber_webhook(
    request: Request,
    background: BackgroundTasks,
    stripe_signature: str = Header(default=""),
):
    payload = await request.body()
    try:
        event = stripe_gateway.construct_event(payload, stripe_signature)
    except Exception:
        # assinatura invalida ou payload malformado: nao vaza detalhe
        raise HTTPException(status_code=400, detail="Assinatura invalida")

    background.add_task(_processar, dict(event))
    return {"received": True}
