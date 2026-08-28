from app.domain.enums import SubscriptionStatus as S


class InvalidTransition(Exception):
    pass


# Origem -> destinos permitidos. Estados terminais têm conjunto vazio.
ALLOWED: dict[S, set[S]] = {
    S.PENDING: {S.ACTIVE, S.INCOMPLETE_EXPIRED, S.CANCELED},
    S.ACTIVE: {S.ACTIVE, S.PAST_DUE, S.CANCELED},
    S.PAST_DUE: {S.ACTIVE, S.PAST_DUE, S.CANCELED},
    S.CANCELED: set(),
    S.INCOMPLETE_EXPIRED: set(),
}


def can_transition(current: S, target: S) -> bool:
    return target in ALLOWED[current]


def apply_transition(current: S, target: S) -> S:
    if not can_transition(current, target):
        raise InvalidTransition(f"{current.value} -> {target.value}")
    return target
