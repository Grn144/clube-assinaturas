# app/api/routes_plans.py
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas import PlanOut
from app.db import get_db
from app.repositories import subscription_repo

router = APIRouter()


@router.get("/plans", response_model=list[PlanOut])
def listar_planos(db: Session = Depends(get_db)):
    return subscription_repo.list_active_plans(db)
