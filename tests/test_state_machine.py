import pytest

from app.domain.enums import SubscriptionStatus as S
from app.domain.state_machine import InvalidTransition, apply_transition, can_transition


def test_pending_para_active_ok():
    assert apply_transition(S.PENDING, S.ACTIVE) is S.ACTIVE


def test_active_para_past_due_ok():
    assert apply_transition(S.ACTIVE, S.PAST_DUE) is S.PAST_DUE


def test_past_due_recupera_para_active():
    assert apply_transition(S.PAST_DUE, S.ACTIVE) is S.ACTIVE


def test_active_para_active_e_permitido():
    # invoice.paid recorrente mantem active
    assert can_transition(S.ACTIVE, S.ACTIVE)


def test_canceled_e_terminal():
    with pytest.raises(InvalidTransition):
        apply_transition(S.CANCELED, S.ACTIVE)


def test_pending_para_past_due_invalido():
    assert not can_transition(S.PENDING, S.PAST_DUE)
