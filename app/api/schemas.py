from pydantic import BaseModel, ConfigDict, EmailStr


class CheckoutIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    plan_id: int


class CheckoutOut(BaseModel):
    checkout_url: str


class PlanOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    amount_cents: int
    currency: str
    interval: str


class SubscriptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    plan_id: int
