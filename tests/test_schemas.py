import pytest
from pydantic import ValidationError

from app.api.schemas import CheckoutIn


def test_checkout_in_valido():
    dto = CheckoutIn(email="ana@exemplo.com", plan_id=1)
    assert dto.plan_id == 1


def test_checkout_in_rejeita_campo_extra():
    # cliente nao pode injetar 'status' ou qualquer campo fora do schema
    with pytest.raises(ValidationError):
        CheckoutIn(email="ana@exemplo.com", plan_id=1, status="active")
