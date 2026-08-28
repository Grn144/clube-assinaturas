# app/api/routes_subscriptions.py
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.api.ratelimit import limiter
from app.api.schemas import CheckoutIn, CheckoutOut, SubscriptionOut
from app.db import get_db
from app.repositories import subscription_repo
from app.services import subscription_service

router = APIRouter(prefix="/subscriptions")


@router.post("/checkout", response_model=CheckoutOut)
@limiter.limit("10/minute")
def criar_checkout(request: Request, payload: CheckoutIn, db: Session = Depends(get_db)):
    try:
        url = subscription_service.start_checkout(db, payload.email, payload.plan_id)
    except subscription_service.PlanNotFound:
        raise HTTPException(status_code=404, detail="Plano nao encontrado")
    return CheckoutOut(checkout_url=url)


@router.get("/{sub_id}", response_model=SubscriptionOut)
def consultar(sub_id: int, db: Session = Depends(get_db)):
    sub = subscription_repo.get_subscription(db, sub_id)
    if sub is None:
        raise HTTPException(status_code=404, detail="Assinatura nao encontrada")
    return sub
