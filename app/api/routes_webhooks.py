# app/api/routes_webhooks.py
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session

from app.adapters import stripe_gateway
from app.db import get_db
from app.services import webhook_service

router = APIRouter()


@router.post("/webhooks/stripe")
async def receber_webhook(
    request: Request,
    background: BackgroundTasks,
    stripe_signature: str = Header(default=""),
    db: Session = Depends(get_db),
):
    payload = await request.body()
    try:
        event = stripe_gateway.construct_event(payload, stripe_signature)
    except Exception:
        # assinatura invalida ou payload malformado: nao vaza detalhe
        raise HTTPException(status_code=400, detail="Assinatura invalida")

    from app.main import get_mailer

    background.add_task(webhook_service.handle, db, dict(event), get_mailer())
    return {"received": True}
