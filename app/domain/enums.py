# app/domain/enums.py
from enum import Enum


class SubscriptionStatus(str, Enum):
    PENDING = "pending"
    ACTIVE = "active"
    PAST_DUE = "past_due"
    CANCELED = "canceled"
    INCOMPLETE_EXPIRED = "incomplete_expired"


class EmailType(str, Enum):
    WELCOME = "welcome"
    RECEIPT = "receipt"
    PAYMENT_FAILED = "payment_failed"
    CANCELED = "canceled"
