# Clube de Assinaturas com Webhooks — Plano de Implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construir uma API FastAPI que gerencia assinaturas recorrentes via Stripe, reagindo a webhooks de forma idempotente para atualizar o status da assinatura e disparar e-mails automáticos.

**Architecture:** Camadas com dependências apontando para dentro (`routers → services → repositories/adapters`). A lógica de negócio (máquina de estados, serviços) não conhece HTTP nem o SDK da Stripe além do que `stripe_gateway` expõe. Webhooks são processados de forma idempotente (tabela `processed_events`) e atômica; e-mails são enviados em `BackgroundTasks` com deduplicação via `email_logs`.

**Tech Stack:** Python 3.12, FastAPI, Pydantic v2 + pydantic-settings, SQLAlchemy 2.0, Alembic, PostgreSQL (Docker), Stripe SDK, Resend, pytest, ruff, slowapi.

**Spec:** [docs/superpowers/specs/2026-08-27-clube-assinaturas-webhooks-design.md](../specs/2026-08-27-clube-assinaturas-webhooks-design.md)

## Global Constraints

- **Sem autenticação de usuário** — cliente identificado por e-mail. A única "auth server-side" é a verificação de assinatura do webhook Stripe.
- **Nunca armazenar dados de cartão** — só e-mail + IDs da Stripe.
- **Segredos só via `.env`** (`pydantic-settings`); nada hardcoded; `.env` no `.gitignore`; `.env.example` só com placeholders.
- **Schemas de entrada Pydantic com `model_config = ConfigDict(extra="forbid")`** — bloqueia mass assignment. Schemas de input ≠ modelos ORM. Cliente nunca seta `status`/`id`/`stripe_*`.
- **`response_model` explícito em toda rota** — nunca serializar ORM cru.
- **Zero SQL com f-string** — só SQLAlchemy.
- **Estilo humanizado:** comentários em PT, escassos, explicando o "porquê". Sem docstring trivial, sem emoji, nomes naturais. Commits incrementais com mensagens naturais em PT. **Não adicionar rodapé `Co-Authored-By` nos commits.**
- Python **3.12**; versões pinadas no `pyproject.toml`.

---

### Task 1: Scaffolding do projeto e configuração

**Files:**
- Create: `pyproject.toml`, `.env.example`, `app/__init__.py`, `app/config.py`
- Test: `tests/test_config.py`, `tests/conftest.py`

**Interfaces:**
- Produces: `app.config.Settings` (pydantic-settings), `app.config.get_settings() -> Settings` (cacheada com `lru_cache`). Campos: `database_url`, `stripe_secret_key`, `stripe_webhook_secret`, `stripe_publishable_key`, `resend_api_key`, `resend_from`, `checkout_success_url`, `checkout_cancel_url`, `allowed_origins: list[str]`, `app_env: str = "dev"`.

- [ ] **Step 1: Criar `pyproject.toml`**

```toml
[project]
name = "clube-assinaturas"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi==0.115.6",
    "uvicorn[standard]==0.34.0",
    "pydantic==2.10.4",
    "pydantic-settings==2.7.1",
    "sqlalchemy==2.0.36",
    "alembic==1.14.0",
    "psycopg[binary]==3.2.3",
    "stripe==11.4.1",
    "resend==2.4.0",
    "slowapi==0.1.9",
]

[project.optional-dependencies]
dev = [
    "pytest==8.3.4",
    "httpx==0.28.1",
    "ruff==0.8.4",
    "pip-audit==2.7.3",
]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.pytest.ini_options]
testpaths = ["tests"]
```

- [ ] **Step 2: Escrever o teste de configuração (falha)**

```python
# tests/test_config.py
from app.config import Settings


def test_settings_lidas_do_ambiente(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@localhost/db")
    monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_test_x")
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_x")
    monkeypatch.setenv("STRIPE_PUBLISHABLE_KEY", "pk_test_x")
    monkeypatch.setenv("RESEND_API_KEY", "re_x")
    monkeypatch.setenv("RESEND_FROM", "clube@exemplo.com")
    monkeypatch.setenv("CHECKOUT_SUCCESS_URL", "http://localhost/ok")
    monkeypatch.setenv("CHECKOUT_CANCEL_URL", "http://localhost/cancel")
    monkeypatch.setenv("ALLOWED_ORIGINS", '["http://localhost:3000"]')

    s = Settings()

    assert s.stripe_secret_key == "sk_test_x"
    assert s.allowed_origins == ["http://localhost:3000"]
```

- [ ] **Step 3: Rodar o teste e ver falhar**

Run: `pytest tests/test_config.py -v`
Expected: FAIL (ModuleNotFoundError: app.config)

- [ ] **Step 4: Implementar `app/config.py`**

```python
# app/config.py
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    stripe_secret_key: str
    stripe_webhook_secret: str
    stripe_publishable_key: str
    resend_api_key: str
    resend_from: str
    checkout_success_url: str
    checkout_cancel_url: str
    allowed_origins: list[str] = ["http://localhost:3000"]
    app_env: str = "dev"


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

Criar `app/__init__.py` vazio e `tests/conftest.py` vazio (por ora).

- [ ] **Step 5: Criar `.env.example`**

```dotenv
DATABASE_URL=postgresql+psycopg://clube:clube@localhost:5432/clube
STRIPE_SECRET_KEY=sk_test_troque_aqui
STRIPE_WEBHOOK_SECRET=whsec_troque_aqui
STRIPE_PUBLISHABLE_KEY=pk_test_troque_aqui
RESEND_API_KEY=re_troque_aqui
RESEND_FROM=clube@seudominio.com
CHECKOUT_SUCCESS_URL=http://localhost:8000/sucesso
CHECKOUT_CANCEL_URL=http://localhost:8000/cancelado
ALLOWED_ORIGINS=["http://localhost:3000"]
APP_ENV=dev
```

- [ ] **Step 6: Rodar o teste e ver passar**

Run: `pip install -e ".[dev]" && pytest tests/test_config.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add pyproject.toml .env.example app/ tests/
git commit -m "Configura projeto e leitura de settings via .env"
```

---

### Task 2: Banco, Docker e Alembic

**Files:**
- Create: `app/db.py`, `docker-compose.yml`, `alembic.ini`, `alembic/env.py`, `alembic/script.py.mako`
- Test: `tests/test_db.py`

**Interfaces:**
- Produces: `app.db.Base` (DeclarativeBase), `app.db.engine`, `app.db.SessionLocal` (sessionmaker), `app.db.get_db()` (generator dependency que dá `Session` e fecha).

- [ ] **Step 1: `docker-compose.yml` (Postgres)**

```yaml
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: clube
      POSTGRES_PASSWORD: clube
      POSTGRES_DB: clube
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data

volumes:
  pgdata:
```

- [ ] **Step 2: Escrever teste de conexão/sessão (falha)**

```python
# tests/test_db.py
from sqlalchemy import text

from app.db import SessionLocal


def test_sessao_executa_query_simples():
    with SessionLocal() as db:
        assert db.execute(text("select 1")).scalar() == 1
```

- [ ] **Step 3: Rodar e ver falhar**

Run: `pytest tests/test_db.py -v`
Expected: FAIL (ImportError app.db)

- [ ] **Step 4: Implementar `app/db.py`**

```python
# app/db.py
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 5: Inicializar Alembic e apontar para `Base`**

Run: `alembic init alembic`

Em `alembic/env.py`, importar metadata e usar a URL das settings:

```python
# trecho relevante de alembic/env.py
from app.config import get_settings
from app.db import Base
import app.domain.models  # noqa: F401  (registra as tabelas na metadata)

config.set_main_option("sqlalchemy.url", get_settings().database_url)
target_metadata = Base.metadata
```

> Nota: `app.domain.models` ainda não existe — o import fica preparado para a Task 3. Não rode `alembic revision` ainda.

- [ ] **Step 6: Subir o banco e rodar o teste**

Run: `docker compose up -d && pytest tests/test_db.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add app/db.py docker-compose.yml alembic.ini alembic/ tests/test_db.py
git commit -m "Adiciona conexao com Postgres e setup do Alembic"
```

---

### Task 3: Modelos de domínio, enum e primeira migration

**Files:**
- Create: `app/domain/__init__.py`, `app/domain/enums.py`, `app/domain/models.py`
- Create (gerado): `alembic/versions/xxxx_inicial.py`
- Test: `tests/test_models.py`

**Interfaces:**
- Produces:
  - `SubscriptionStatus(str, Enum)`: `PENDING="pending"`, `ACTIVE="active"`, `PAST_DUE="past_due"`, `CANCELED="canceled"`, `INCOMPLETE_EXPIRED="incomplete_expired"`.
  - `EmailType(str, Enum)`: `WELCOME="welcome"`, `RECEIPT="receipt"`, `PAYMENT_FAILED="payment_failed"`, `CANCELED="canceled"`.
  - Modelos ORM: `Plan(id, name, stripe_price_id, amount_cents, currency, interval, active)`, `Customer(id, email, stripe_customer_id, created_at)`, `Subscription(id, customer_id, plan_id, stripe_subscription_id, status, current_period_end, created_at, updated_at)`, `ProcessedEvent(stripe_event_id, type, processed_at)`, `EmailLog(id, customer_id, type, to, provider_message_id, status, event_id, created_at)`.

- [ ] **Step 1: `app/domain/enums.py`**

```python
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
```

- [ ] **Step 2: Escrever teste dos modelos (falha)**

```python
# tests/test_models.py
from datetime import datetime

from app.domain.enums import SubscriptionStatus
from app.domain.models import Customer, Plan, Subscription


def test_cria_assinatura_pending(db_session):
    plan = Plan(name="Mensal", stripe_price_id="price_1", amount_cents=1990,
                currency="brl", interval="month", active=True)
    customer = Customer(email="ana@exemplo.com", stripe_customer_id="cus_1")
    db_session.add_all([plan, customer])
    db_session.flush()

    sub = Subscription(customer_id=customer.id, plan_id=plan.id,
                       status=SubscriptionStatus.PENDING)
    db_session.add(sub)
    db_session.flush()

    assert sub.id is not None
    assert sub.status is SubscriptionStatus.PENDING
    assert isinstance(customer.created_at, datetime)
```

Adicionar fixture `db_session` em `tests/conftest.py` (transação com rollback):

```python
# tests/conftest.py
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.db import Base
import app.domain.models  # noqa: F401


@pytest.fixture(scope="session")
def _engine():
    eng = create_engine(get_settings().database_url)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)


@pytest.fixture
def db_session(_engine):
    conn = _engine.connect()
    trans = conn.begin()
    db = sessionmaker(bind=conn, expire_on_commit=False)()
    try:
        yield db
    finally:
        db.close()
        trans.rollback()
        conn.close()
```

- [ ] **Step 3: Rodar e ver falhar**

Run: `pytest tests/test_models.py -v`
Expected: FAIL (ImportError app.domain.models)

- [ ] **Step 4: Implementar `app/domain/models.py`**

```python
# app/domain/models.py
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base
from app.domain.enums import EmailType, SubscriptionStatus


class Plan(Base):
    __tablename__ = "plans"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    stripe_price_id: Mapped[str] = mapped_column(String(120), unique=True)
    amount_cents: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="brl")
    interval: Mapped[str] = mapped_column(String(10))  # month | year
    active: Mapped[bool] = mapped_column(default=True)


class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    stripe_customer_id: Mapped[str | None] = mapped_column(String(120), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    plan_id: Mapped[int] = mapped_column(ForeignKey("plans.id"))
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(120), unique=True, index=True)
    status: Mapped[SubscriptionStatus] = mapped_column(default=SubscriptionStatus.PENDING)
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    customer: Mapped[Customer] = relationship()
    plan: Mapped[Plan] = relationship()


class ProcessedEvent(Base):
    __tablename__ = "processed_events"

    stripe_event_id: Mapped[str] = mapped_column(String(120), primary_key=True)
    type: Mapped[str] = mapped_column(String(80))
    processed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EmailLog(Base):
    __tablename__ = "email_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"))
    type: Mapped[EmailType] = mapped_column(String(30))
    to: Mapped[str] = mapped_column(String(255))
    provider_message_id: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(30), default="sent")
    event_id: Mapped[str | None] = mapped_column(String(120), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

- [ ] **Step 5: Rodar e ver passar**

Run: `pytest tests/test_models.py -v`
Expected: PASS

- [ ] **Step 6: Gerar a migration inicial e aplicar**

Run: `alembic revision --autogenerate -m "tabelas iniciais" && alembic upgrade head`
Conferir o arquivo gerado em `alembic/versions/` (as 5 tabelas devem aparecer).

- [ ] **Step 7: Commit**

```bash
git add app/domain/ alembic/versions/ tests/test_models.py tests/conftest.py
git commit -m "Cria modelos de dominio e migration inicial"
```

---

### Task 4: Máquina de estados

**Files:**
- Create: `app/domain/state_machine.py`
- Test: `tests/test_state_machine.py`

**Interfaces:**
- Produces:
  - `class InvalidTransition(Exception)`
  - `ALLOWED: dict[SubscriptionStatus, set[SubscriptionStatus]]`
  - `can_transition(current: SubscriptionStatus, target: SubscriptionStatus) -> bool`
  - `apply_transition(current: SubscriptionStatus, target: SubscriptionStatus) -> SubscriptionStatus` (retorna `target` se permitido; senão levanta `InvalidTransition`).

> Decisão de design: a máquina lida só com **status** (não conhece nomes de eventos Stripe). O mapeamento evento→status vive no `webhook_service` (Task 8). Mantém a máquina pura e testável.

- [ ] **Step 1: Escrever os testes (falha)**

```python
# tests/test_state_machine.py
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
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `pytest tests/test_state_machine.py -v`
Expected: FAIL (ImportError)

- [ ] **Step 3: Implementar `app/domain/state_machine.py`**

```python
# app/domain/state_machine.py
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
```

- [ ] **Step 4: Rodar e ver passar**

Run: `pytest tests/test_state_machine.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add app/domain/state_machine.py tests/test_state_machine.py
git commit -m "Cria maquina de estados da assinatura"
```

---

### Task 5: Repositórios

**Files:**
- Create: `app/repositories/__init__.py`, `app/repositories/subscription_repo.py`, `app/repositories/processed_event_repo.py`, `app/repositories/email_log_repo.py`
- Test: `tests/test_repositories.py`

> Refinamento vs. spec: adicionei `email_log_repo.py` (a spec citava dois repos). O `EmailLog` precisa de persistência própria para a idempotência de e-mail; separá-lo mantém cada arquivo com uma responsabilidade.

**Interfaces:**
- Produces (todas recebem `db: Session` como 1º arg):
  - `subscription_repo.get_plan(db, plan_id) -> Plan | None`
  - `subscription_repo.list_active_plans(db) -> list[Plan]`
  - `subscription_repo.get_or_create_customer(db, email) -> Customer`
  - `subscription_repo.create_subscription(db, customer_id, plan_id, status) -> Subscription`
  - `subscription_repo.get_subscription(db, sub_id) -> Subscription | None`
  - `subscription_repo.get_by_stripe_subscription_id(db, stripe_sub_id) -> Subscription | None`
  - `processed_event_repo.already_processed(db, event_id) -> bool`
  - `processed_event_repo.mark_processed(db, event_id, event_type) -> None`
  - `email_log_repo.already_sent(db, event_id, email_type) -> bool`
  - `email_log_repo.record(db, customer_id, email_type, to, provider_message_id, event_id) -> None`

- [ ] **Step 1: Escrever testes (falha)**

```python
# tests/test_repositories.py
from app.domain.enums import EmailType, SubscriptionStatus
from app.domain.models import Plan
from app.repositories import email_log_repo, processed_event_repo, subscription_repo


def _plano(db):
    p = Plan(name="Mensal", stripe_price_id="price_x", amount_cents=1990,
             currency="brl", interval="month", active=True)
    db.add(p)
    db.flush()
    return p


def test_get_or_create_customer_e_idempotente(db_session):
    c1 = subscription_repo.get_or_create_customer(db_session, "ana@exemplo.com")
    c2 = subscription_repo.get_or_create_customer(db_session, "ana@exemplo.com")
    assert c1.id == c2.id


def test_cria_e_busca_assinatura(db_session):
    plano = _plano(db_session)
    cliente = subscription_repo.get_or_create_customer(db_session, "jo@exemplo.com")
    sub = subscription_repo.create_subscription(
        db_session, cliente.id, plano.id, SubscriptionStatus.PENDING
    )
    assert subscription_repo.get_subscription(db_session, sub.id).id == sub.id


def test_processed_event_marca_e_detecta(db_session):
    assert not processed_event_repo.already_processed(db_session, "evt_1")
    processed_event_repo.mark_processed(db_session, "evt_1", "invoice.paid")
    db_session.flush()
    assert processed_event_repo.already_processed(db_session, "evt_1")


def test_email_log_dedup(db_session):
    cliente = subscription_repo.get_or_create_customer(db_session, "z@exemplo.com")
    assert not email_log_repo.already_sent(db_session, "evt_9", EmailType.WELCOME)
    email_log_repo.record(db_session, cliente.id, EmailType.WELCOME,
                          "z@exemplo.com", "msg_1", "evt_9")
    db_session.flush()
    assert email_log_repo.already_sent(db_session, "evt_9", EmailType.WELCOME)
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `pytest tests/test_repositories.py -v`
Expected: FAIL (ImportError)

- [ ] **Step 3: Implementar os repositórios**

```python
# app/repositories/subscription_repo.py
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import SubscriptionStatus
from app.domain.models import Customer, Plan, Subscription


def get_plan(db: Session, plan_id: int) -> Plan | None:
    return db.get(Plan, plan_id)


def list_active_plans(db: Session) -> list[Plan]:
    return list(db.scalars(select(Plan).where(Plan.active.is_(True))))


def get_or_create_customer(db: Session, email: str) -> Customer:
    customer = db.scalar(select(Customer).where(Customer.email == email))
    if customer is None:
        customer = Customer(email=email)
        db.add(customer)
        db.flush()
    return customer


def create_subscription(
    db: Session, customer_id: int, plan_id: int, status: SubscriptionStatus
) -> Subscription:
    sub = Subscription(customer_id=customer_id, plan_id=plan_id, status=status)
    db.add(sub)
    db.flush()
    return sub


def get_subscription(db: Session, sub_id: int) -> Subscription | None:
    return db.get(Subscription, sub_id)


def get_by_stripe_subscription_id(db: Session, stripe_sub_id: str) -> Subscription | None:
    return db.scalar(
        select(Subscription).where(Subscription.stripe_subscription_id == stripe_sub_id)
    )
```

```python
# app/repositories/processed_event_repo.py
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.models import ProcessedEvent


def already_processed(db: Session, event_id: str) -> bool:
    return db.get(ProcessedEvent, event_id) is not None


def mark_processed(db: Session, event_id: str, event_type: str) -> None:
    db.add(ProcessedEvent(stripe_event_id=event_id, type=event_type))
```

```python
# app/repositories/email_log_repo.py
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.domain.enums import EmailType
from app.domain.models import EmailLog


def already_sent(db: Session, event_id: str, email_type: EmailType) -> bool:
    stmt = select(EmailLog).where(
        EmailLog.event_id == event_id, EmailLog.type == email_type
    )
    return db.scalar(stmt) is not None


def record(
    db: Session,
    customer_id: int,
    email_type: EmailType,
    to: str,
    provider_message_id: str | None,
    event_id: str | None,
) -> None:
    db.add(
        EmailLog(
            customer_id=customer_id,
            type=email_type,
            to=to,
            provider_message_id=provider_message_id,
            event_id=event_id,
        )
    )
```

Criar `app/repositories/__init__.py` vazio.

- [ ] **Step 4: Rodar e ver passar**

Run: `pytest tests/test_repositories.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add app/repositories/ tests/test_repositories.py
git commit -m "Adiciona repositorios de assinatura, eventos e emails"
```

---

### Task 6: Mailer (abstração + fake + Resend) e templates

**Files:**
- Create: `app/adapters/__init__.py`, `app/adapters/mailer/__init__.py`, `app/adapters/mailer/base.py`, `app/adapters/mailer/fake_mailer.py`, `app/adapters/mailer/resend_mailer.py`, `app/emails/__init__.py`, `app/emails/templates.py`
- Test: `tests/test_mailer.py`, `tests/test_templates.py`

**Interfaces:**
- Produces:
  - `base.Mailer` (Protocol): `send(self, to: str, subject: str, html: str) -> str`
  - `fake_mailer.FakeMailer` — guarda em `self.sent: list[dict]`, retorna `"fake-<n>"`.
  - `resend_mailer.ResendMailer(api_key, sender)` — usa SDK Resend, retorna id.
  - `templates.render(email_type: EmailType, plan_name: str, amount_cents: int = 0, currency: str = "brl") -> tuple[str, str]` (assunto, html).

- [ ] **Step 1: Testes do FakeMailer e templates (falha)**

```python
# tests/test_mailer.py
from app.adapters.mailer.fake_mailer import FakeMailer


def test_fake_mailer_registra_envio():
    m = FakeMailer()
    mid = m.send("ana@exemplo.com", "Oi", "<p>oi</p>")
    assert mid.startswith("fake-")
    assert m.sent[0]["to"] == "ana@exemplo.com"
```

```python
# tests/test_templates.py
from app.domain.enums import EmailType
from app.emails.templates import render


def test_boas_vindas_menciona_plano():
    assunto, html = render(EmailType.WELCOME, plan_name="Mensal")
    assert "Mensal" in html
    assert assunto


def test_recibo_mostra_valor_formatado():
    assunto, html = render(EmailType.RECEIPT, plan_name="Anual",
                           amount_cents=1990, currency="brl")
    assert "19,90" in html
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `pytest tests/test_mailer.py tests/test_templates.py -v`
Expected: FAIL (ImportError)

- [ ] **Step 3: Implementar base, fake e templates**

```python
# app/adapters/mailer/base.py
from typing import Protocol


class Mailer(Protocol):
    def send(self, to: str, subject: str, html: str) -> str: ...
```

```python
# app/adapters/mailer/fake_mailer.py
from itertools import count


class FakeMailer:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self._seq = count(1)

    def send(self, to: str, subject: str, html: str) -> str:
        mid = f"fake-{next(self._seq)}"
        self.sent.append({"to": to, "subject": subject, "html": html, "id": mid})
        return mid
```

```python
# app/emails/templates.py
from app.domain.enums import EmailType


def _reais(amount_cents: int, currency: str) -> str:
    valor = f"{amount_cents / 100:.2f}".replace(".", ",")
    return f"{currency.upper()} {valor}"


def render(
    email_type: EmailType,
    plan_name: str,
    amount_cents: int = 0,
    currency: str = "brl",
) -> tuple[str, str]:
    if email_type is EmailType.WELCOME:
        return (
            "Bem-vindo ao clube!",
            f"<p>Sua assinatura do plano <strong>{plan_name}</strong> está ativa. "
            f"Obrigado por entrar no clube.</p>",
        )
    if email_type is EmailType.RECEIPT:
        return (
            "Recebemos seu pagamento",
            f"<p>Pagamento do plano <strong>{plan_name}</strong> no valor de "
            f"{_reais(amount_cents, currency)} confirmado.</p>",
        )
    if email_type is EmailType.PAYMENT_FAILED:
        return (
            "Falha no pagamento da sua assinatura",
            f"<p>Não conseguimos cobrar o plano <strong>{plan_name}</strong>. "
            f"Atualize sua forma de pagamento para não perder o acesso.</p>",
        )
    # EmailType.CANCELED
    return (
        "Sua assinatura foi cancelada",
        f"<p>O plano <strong>{plan_name}</strong> foi cancelado. "
        f"Sentiremos sua falta.</p>",
    )
```

Criar os `__init__.py` vazios.

- [ ] **Step 4: Rodar e ver passar**

Run: `pytest tests/test_mailer.py tests/test_templates.py -v`
Expected: PASS

- [ ] **Step 5: Implementar `ResendMailer` (sem teste de rede)**

```python
# app/adapters/mailer/resend_mailer.py
import resend


class ResendMailer:
    def __init__(self, api_key: str, sender: str) -> None:
        resend.api_key = api_key
        self._sender = sender

    def send(self, to: str, subject: str, html: str) -> str:
        resp = resend.Emails.send(
            {"from": self._sender, "to": [to], "subject": subject, "html": html}
        )
        return resp["id"]
```

- [ ] **Step 6: Commit**

```bash
git add app/adapters/ app/emails/ tests/test_mailer.py tests/test_templates.py
git commit -m "Adiciona abstracao de email, fake, Resend e templates"
```

---

### Task 7: Gateway Stripe (adapter)

**Files:**
- Create: `app/adapters/stripe_gateway.py`
- Test: `tests/test_stripe_gateway.py`

**Interfaces:**
- Produces:
  - `@dataclass CheckoutSession: id: str, url: str`
  - `ensure_customer(email: str) -> str` (retorna `stripe_customer_id`)
  - `create_checkout_session(customer_id: str, price_id: str, client_reference_id: str) -> CheckoutSession`
  - `construct_event(payload: bytes, sig_header: str) -> stripe.Event` (verifica assinatura; propaga `stripe.error.SignatureVerificationError`)
  - Helpers de extração: `subscription_id_from_event(event) -> str | None`, `client_reference_from_event(event) -> str | None`

- [ ] **Step 1: Testes com o SDK mockado (falha)**

```python
# tests/test_stripe_gateway.py
from unittest.mock import MagicMock, patch

from app.adapters import stripe_gateway


@patch("app.adapters.stripe_gateway.stripe.checkout.Session.create")
def test_create_checkout_session(mock_create):
    mock_create.return_value = MagicMock(id="cs_1", url="https://stripe/cs_1")
    sess = stripe_gateway.create_checkout_session("cus_1", "price_1", "42")
    assert sess.id == "cs_1"
    assert sess.url == "https://stripe/cs_1"
    # client_reference_id precisa ir no payload para ligar ao nosso registro local
    assert mock_create.call_args.kwargs["client_reference_id"] == "42"


@patch("app.adapters.stripe_gateway.stripe.Webhook.construct_event")
def test_construct_event_delega_verificacao(mock_construct):
    mock_construct.return_value = {"id": "evt_1", "type": "invoice.paid"}
    ev = stripe_gateway.construct_event(b"{}", "assinatura")
    assert ev["id"] == "evt_1"
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `pytest tests/test_stripe_gateway.py -v`
Expected: FAIL (ImportError)

- [ ] **Step 3: Implementar `app/adapters/stripe_gateway.py`**

```python
# app/adapters/stripe_gateway.py
from dataclasses import dataclass

import stripe

from app.config import get_settings

_settings = get_settings()
stripe.api_key = _settings.stripe_secret_key


@dataclass
class CheckoutSession:
    id: str
    url: str


def ensure_customer(email: str) -> str:
    existentes = stripe.Customer.list(email=email, limit=1).data
    if existentes:
        return existentes[0].id
    return stripe.Customer.create(email=email).id


def create_checkout_session(
    customer_id: str, price_id: str, client_reference_id: str
) -> CheckoutSession:
    sess = stripe.checkout.Session.create(
        mode="subscription",
        customer=customer_id,
        line_items=[{"price": price_id, "quantity": 1}],
        client_reference_id=client_reference_id,
        success_url=_settings.checkout_success_url,
        cancel_url=_settings.checkout_cancel_url,
    )
    return CheckoutSession(id=sess.id, url=sess.url)


def construct_event(payload: bytes, sig_header: str) -> stripe.Event:
    # Propaga SignatureVerificationError de proposito: a rota traduz para 400.
    return stripe.Webhook.construct_event(
        payload, sig_header, _settings.stripe_webhook_secret
    )


def subscription_id_from_event(event) -> str | None:
    obj = event["data"]["object"]
    if obj.get("object") == "subscription":
        return obj.get("id")
    return obj.get("subscription")  # checkout.session e invoice trazem aqui


def client_reference_from_event(event) -> str | None:
    return event["data"]["object"].get("client_reference_id")
```

- [ ] **Step 4: Rodar e ver passar**

Run: `pytest tests/test_stripe_gateway.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add app/adapters/stripe_gateway.py tests/test_stripe_gateway.py
git commit -m "Adiciona gateway da Stripe (checkout e verificacao de webhook)"
```

---

### Task 8: Serviço de assinatura (checkout)

**Files:**
- Create: `app/services/__init__.py`, `app/services/subscription_service.py`
- Test: `tests/test_subscription_service.py`

**Interfaces:**
- Consumes: `subscription_repo`, `stripe_gateway.ensure_customer`, `stripe_gateway.create_checkout_session`.
- Produces:
  - `class PlanNotFound(Exception)`
  - `start_checkout(db, email: str, plan_id: int, gateway=stripe_gateway) -> str` (retorna `checkout_url`). Cria/reusa customer, garante `stripe_customer_id`, cria `Subscription` local em `PENDING`, cria a Checkout Session passando `client_reference_id=str(sub.id)`.

> `gateway` é injetável (default = módulo real) para os testes passarem um dublê sem rede.

- [ ] **Step 1: Teste do serviço (falha)**

```python
# tests/test_subscription_service.py
from types import SimpleNamespace

import pytest

from app.domain.enums import SubscriptionStatus
from app.domain.models import Plan
from app.repositories import subscription_repo
from app.services import subscription_service


class GatewayFake:
    def ensure_customer(self, email):
        return "cus_fake"

    def create_checkout_session(self, customer_id, price_id, client_reference_id):
        self.ref = client_reference_id
        return SimpleNamespace(id="cs_1", url="https://stripe/cs_1")


def test_start_checkout_cria_pending_e_retorna_url(db_session):
    plano = Plan(name="Mensal", stripe_price_id="price_1", amount_cents=1990,
                 currency="brl", interval="month", active=True)
    db_session.add(plano)
    db_session.flush()

    gw = GatewayFake()
    url = subscription_service.start_checkout(
        db_session, "ana@exemplo.com", plano.id, gateway=gw
    )

    assert url == "https://stripe/cs_1"
    cliente = subscription_repo.get_or_create_customer(db_session, "ana@exemplo.com")
    assert cliente.stripe_customer_id == "cus_fake"
    # o client_reference_id precisa ser o id da assinatura local
    sub = subscription_repo.get_subscription(db_session, int(gw.ref))
    assert sub.status is SubscriptionStatus.PENDING


def test_start_checkout_plano_inexistente(db_session):
    with pytest.raises(subscription_service.PlanNotFound):
        subscription_service.start_checkout(db_session, "ana@exemplo.com", 999,
                                            gateway=GatewayFake())
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `pytest tests/test_subscription_service.py -v`
Expected: FAIL (ImportError)

- [ ] **Step 3: Implementar `app/services/subscription_service.py`**

```python
# app/services/subscription_service.py
from sqlalchemy.orm import Session

from app.adapters import stripe_gateway
from app.domain.enums import SubscriptionStatus
from app.repositories import subscription_repo


class PlanNotFound(Exception):
    pass


def start_checkout(db: Session, email: str, plan_id: int, gateway=stripe_gateway) -> str:
    plano = subscription_repo.get_plan(db, plan_id)
    if plano is None or not plano.active:
        raise PlanNotFound(str(plan_id))

    customer = subscription_repo.get_or_create_customer(db, email)
    if customer.stripe_customer_id is None:
        customer.stripe_customer_id = gateway.ensure_customer(email)
        db.flush()

    sub = subscription_repo.create_subscription(
        db, customer.id, plano.id, SubscriptionStatus.PENDING
    )

    sessao = gateway.create_checkout_session(
        customer.stripe_customer_id, plano.stripe_price_id, str(sub.id)
    )
    db.commit()
    return sessao.url
```

- [ ] **Step 4: Rodar e ver passar**

Run: `pytest tests/test_subscription_service.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add app/services/ tests/test_subscription_service.py
git commit -m "Adiciona servico de checkout de assinatura"
```

---

### Task 9: Serviço de webhook (transição + idempotência + e-mail)

**Files:**
- Create: `app/services/webhook_service.py`
- Test: `tests/test_webhook_service.py`

**Interfaces:**
- Consumes: `state_machine`, `subscription_repo`, `processed_event_repo`, `email_log_repo`, `templates.render`, um `Mailer`.
- Produces:
  - `EVENT_TARGET: dict[str, SubscriptionStatus]`
  - `handle(db, event: dict, mailer: Mailer) -> None` — orquestra tudo. Idempotência de evento no começo; transição + `mark_processed` na mesma transação (um `db.commit()`); e-mail enviado **após** o commit, deduplicado por `email_log_repo.already_sent`.
  - `_email_type_for(event_type, previous_status, target) -> EmailType | None` (regra: 1ª vez → ACTIVE = WELCOME; `invoice.paid` já ativo = RECEIPT; PAST_DUE = PAYMENT_FAILED; CANCELED = CANCELED).

- [ ] **Step 1: Testes (falha) — transição, idempotência, dedup de e-mail**

```python
# tests/test_webhook_service.py
from app.adapters.mailer.fake_mailer import FakeMailer
from app.domain.enums import SubscriptionStatus
from app.domain.models import Plan, Subscription
from app.repositories import subscription_repo
from app.services import webhook_service


def _pending_sub(db):
    plano = Plan(name="Mensal", stripe_price_id="price_1", amount_cents=1990,
                 currency="brl", interval="month", active=True)
    cliente = subscription_repo.get_or_create_customer(db, "ana@exemplo.com")
    db.add(plano)
    db.flush()
    sub = Subscription(customer_id=cliente.id, plan_id=plano.id,
                       stripe_subscription_id="sub_1",
                       status=SubscriptionStatus.PENDING)
    db.add(sub)
    db.flush()
    return sub


def _event(evt_id, evt_type, sub_id="sub_1", client_ref=None):
    obj = {"object": "subscription", "id": sub_id}
    if client_ref is not None:
        obj = {"object": "checkout.session", "subscription": sub_id,
               "client_reference_id": client_ref}
    return {"id": evt_id, "type": evt_type, "data": {"object": obj}}


def test_subscription_created_ativa_e_manda_boas_vindas(db_session):
    sub = _pending_sub(db_session)
    mailer = FakeMailer()
    webhook_service.handle(db_session,
                           _event("evt_1", "customer.subscription.created"), mailer)
    db_session.refresh(sub)
    assert sub.status is SubscriptionStatus.ACTIVE
    assert mailer.sent[0]["subject"] == "Bem-vindo ao clube!"


def test_evento_repetido_nao_reprocessa(db_session):
    _pending_sub(db_session)
    mailer = FakeMailer()
    ev = _event("evt_1", "customer.subscription.created")
    webhook_service.handle(db_session, ev, mailer)
    webhook_service.handle(db_session, ev, mailer)  # mesmo id
    assert len(mailer.sent) == 1


def test_payment_failed_vai_para_past_due(db_session):
    sub = _pending_sub(db_session)
    sub.status = SubscriptionStatus.ACTIVE
    db_session.flush()
    mailer = FakeMailer()
    webhook_service.handle(db_session,
                           _event("evt_2", "invoice.payment_failed"), mailer)
    db_session.refresh(sub)
    assert sub.status is SubscriptionStatus.PAST_DUE
    assert "Falha" in mailer.sent[0]["subject"]
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `pytest tests/test_webhook_service.py -v`
Expected: FAIL (ImportError)

- [ ] **Step 3: Implementar `app/services/webhook_service.py`**

```python
# app/services/webhook_service.py
from sqlalchemy.orm import Session

from app.adapters import stripe_gateway
from app.adapters.mailer.base import Mailer
from app.domain.enums import EmailType, SubscriptionStatus
from app.domain.models import Subscription
from app.domain.state_machine import InvalidTransition, apply_transition
from app.emails import templates
from app.repositories import email_log_repo, processed_event_repo, subscription_repo

EVENT_TARGET: dict[str, SubscriptionStatus] = {
    "checkout.session.completed": SubscriptionStatus.ACTIVE,
    "customer.subscription.created": SubscriptionStatus.ACTIVE,
    "invoice.paid": SubscriptionStatus.ACTIVE,
    "invoice.payment_failed": SubscriptionStatus.PAST_DUE,
    "customer.subscription.deleted": SubscriptionStatus.CANCELED,
}


def _email_type_for(
    event_type: str, previous: SubscriptionStatus, target: SubscriptionStatus
) -> EmailType | None:
    if target is SubscriptionStatus.ACTIVE and previous is not SubscriptionStatus.ACTIVE:
        return EmailType.WELCOME
    if event_type == "invoice.paid" and previous is SubscriptionStatus.ACTIVE:
        return EmailType.RECEIPT
    if target is SubscriptionStatus.PAST_DUE:
        return EmailType.PAYMENT_FAILED
    if target is SubscriptionStatus.CANCELED:
        return EmailType.CANCELED
    return None


def _find_subscription(db: Session, event: dict) -> Subscription | None:
    ref = stripe_gateway.client_reference_from_event(event)
    if ref is not None:
        sub = subscription_repo.get_subscription(db, int(ref))
        if sub is not None:
            return sub
    stripe_sub_id = stripe_gateway.subscription_id_from_event(event)
    if stripe_sub_id is None:
        return None
    return subscription_repo.get_by_stripe_subscription_id(db, stripe_sub_id)


def handle(db: Session, event: dict, mailer: Mailer) -> None:
    event_id = event["id"]
    event_type = event["type"]

    if processed_event_repo.already_processed(db, event_id):
        return

    target = EVENT_TARGET.get(event_type)
    if target is None:
        # evento que nao nos interessa: marca como visto e sai
        processed_event_repo.mark_processed(db, event_id, event_type)
        db.commit()
        return

    sub = _find_subscription(db, event)
    if sub is None:
        processed_event_repo.mark_processed(db, event_id, event_type)
        db.commit()
        return

    previous = sub.status
    try:
        sub.status = apply_transition(previous, target)
    except InvalidTransition:
        # estado atrasado/fora de ordem: nao corrompe, so registra o evento
        processed_event_repo.mark_processed(db, event_id, event_type)
        db.commit()
        return

    # liga o id da Stripe no primeiro evento que o traz
    stripe_sub_id = stripe_gateway.subscription_id_from_event(event)
    if stripe_sub_id and sub.stripe_subscription_id is None:
        sub.stripe_subscription_id = stripe_sub_id

    processed_event_repo.mark_processed(db, event_id, event_type)
    db.commit()

    email_type = _email_type_for(event_type, previous, sub.status)
    if email_type is None:
        return
    if email_log_repo.already_sent(db, event_id, email_type):
        return

    plano = subscription_repo.get_plan(db, sub.plan_id)
    assunto, html = templates.render(
        email_type, plano.name, plano.amount_cents, plano.currency
    )
    to = sub.customer.email
    msg_id = mailer.send(to, assunto, html)
    email_log_repo.record(db, sub.customer_id, email_type, to, msg_id, event_id)
    db.commit()
```

- [ ] **Step 4: Rodar e ver passar**

Run: `pytest tests/test_webhook_service.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add app/services/webhook_service.py tests/test_webhook_service.py
git commit -m "Adiciona processamento idempotente de webhooks com disparo de email"
```

---

### Task 10: Schemas de API (entrada/saída)

**Files:**
- Create: `app/api/__init__.py`, `app/api/schemas.py`
- Test: `tests/test_schemas.py`

**Interfaces:**
- Produces (Pydantic v2, todos os de entrada com `extra="forbid"`):
  - `CheckoutIn(email: EmailStr, plan_id: int)`
  - `CheckoutOut(checkout_url: str)`
  - `PlanOut(id: int, name: str, amount_cents: int, currency: str, interval: str)` (`from_attributes=True`)
  - `SubscriptionOut(id: int, status: str, plan_id: int)` (`from_attributes=True`)

- [ ] **Step 1: Teste (falha) — mass assignment bloqueado**

```python
# tests/test_schemas.py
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
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `pytest tests/test_schemas.py -v`
Expected: FAIL (ImportError)

- [ ] **Step 3: Implementar `app/api/schemas.py`**

```python
# app/api/schemas.py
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
```

- [ ] **Step 4: Rodar e ver passar**

Run: `pytest tests/test_schemas.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add app/api/schemas.py tests/test_schemas.py
git commit -m "Adiciona schemas de entrada e saida da API"
```

---

### Task 11: Rotas, middlewares de segurança e app principal

**Files:**
- Create: `app/api/routes_plans.py`, `app/api/routes_subscriptions.py`, `app/api/routes_webhooks.py`, `app/api/security.py`, `app/main.py`
- Test: `tests/test_api.py`

**Interfaces:**
- Consumes: `subscription_service`, `webhook_service`, `stripe_gateway.construct_event`, repos, schemas, `get_db`.
- Produces: `app.main.app` (FastAPI). Rotas: `GET /plans`, `POST /subscriptions/checkout`, `GET /subscriptions/{id}`, `POST /webhooks/stripe`, `GET /health`. Middleware de security headers + CORS + handler de exceção genérico + rate limit (slowapi).
- O `Mailer` concreto é injetado via dependency `get_mailer()` (ResendMailer em prod), sobrescrevível nos testes por `FakeMailer`.

- [ ] **Step 1: Testes de API com TestClient (falha)**

```python
# tests/test_api.py
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.adapters.mailer.fake_mailer import FakeMailer
from app.db import get_db
from app.domain.models import Plan
from app.main import app, get_mailer

_fake_mailer = FakeMailer()


def _override_db(db_session):
    def _dep():
        yield db_session
    return _dep


def test_health_ok():
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}


def test_lista_planos(db_session):
    db_session.add(Plan(name="Mensal", stripe_price_id="price_1", amount_cents=1990,
                        currency="brl", interval="month", active=True))
    db_session.flush()
    app.dependency_overrides[get_db] = _override_db(db_session)
    with TestClient(app) as client:
        dados = client.get("/plans").json()
    app.dependency_overrides.clear()
    assert dados[0]["name"] == "Mensal"


def test_webhook_assinatura_invalida_retorna_400(db_session):
    app.dependency_overrides[get_db] = _override_db(db_session)
    with patch("app.api.routes_webhooks.stripe_gateway.construct_event",
               side_effect=ValueError("assinatura invalida")):
        with TestClient(app) as client:
            r = client.post("/webhooks/stripe", content=b"{}",
                            headers={"Stripe-Signature": "x"})
    app.dependency_overrides.clear()
    assert r.status_code == 400
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `pytest tests/test_api.py -v`
Expected: FAIL (ImportError)

- [ ] **Step 3: Implementar `app/api/security.py` (headers)**

```python
# app/api/security.py
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'none'",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        for k, v in _HEADERS.items():
            response.headers.setdefault(k, v)
        response.headers.pop("server", None)
        return response
```

- [ ] **Step 4: Implementar as rotas**

```python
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
```

```python
# app/api/routes_subscriptions.py
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas import CheckoutIn, CheckoutOut, SubscriptionOut
from app.db import get_db
from app.repositories import subscription_repo
from app.services import subscription_service

router = APIRouter(prefix="/subscriptions")


@router.post("/checkout", response_model=CheckoutOut)
def criar_checkout(payload: CheckoutIn, db: Session = Depends(get_db)):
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
```

```python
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
```

> Nota de implementação: em produção o `BackgroundTask` precisa de uma sessão própria (a de `get_db` fecha ao fim da request). Ajuste ao integrar: dentro de `handle`, abrir `SessionLocal()` se `db` estiver fechada, ou passar uma factory. Cobrir isso ao escrever o teste de integração do webhook (Task 12).

- [ ] **Step 5: Implementar `app/main.py`**

```python
# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.adapters.mailer.resend_mailer import ResendMailer
from app.api import routes_plans, routes_subscriptions, routes_webhooks
from app.api.security import SecurityHeadersMiddleware
from app.config import get_settings

settings = get_settings()
limiter = Limiter(key_func=get_remote_address)


def get_mailer():
    return ResendMailer(settings.resend_api_key, settings.resend_from)


app = FastAPI(title="Clube de Assinaturas")
app.state.limiter = limiter
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def erro_generico(request, exc):
    # nao vaza stack trace pro cliente
    return JSONResponse(status_code=500, content={"detail": "Erro interno"})


@app.get("/health")
def health():
    return {"status": "ok"}


app.include_router(routes_plans.router)
app.include_router(routes_subscriptions.router)
app.include_router(routes_webhooks.router)
```

- [ ] **Step 6: Rodar e ver passar**

Run: `pytest tests/test_api.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add app/api/ app/main.py tests/test_api.py
git commit -m "Adiciona rotas, headers de seguranca e app principal"
```

---

### Task 12: Rate limit no checkout + teste de integração do webhook

**Files:**
- Modify: `app/api/routes_subscriptions.py` (aplicar `@limiter.limit`), `app/api/routes_webhooks.py` (sessão própria no background)
- Test: `tests/test_webhook_integration.py`

**Interfaces:**
- Consumes: `limiter` de `app.main`.
- Produces: comportamento de rate limit no `POST /subscriptions/checkout` (ex.: `10/minute`); `handle` do webhook rodando com `SessionLocal()` própria.

- [ ] **Step 1: Ajustar o webhook para abrir sessão própria no background**

Trocar a dependency de sessão por uma factory no background:

```python
# app/api/routes_webhooks.py (trecho novo do handler)
from app.db import SessionLocal


def _processar(event: dict):
    with SessionLocal() as db:
        from app.main import get_mailer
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
        raise HTTPException(status_code=400, detail="Assinatura invalida")
    background.add_task(_processar, dict(event))
    return {"received": True}
```

- [ ] **Step 2: Teste de integração (falha) — fluxo ponta a ponta com Stripe mockado**

```python
# tests/test_webhook_integration.py
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.domain.enums import SubscriptionStatus
from app.domain.models import Plan, Subscription
from app.main import app
from app.repositories import subscription_repo


@patch("app.api.routes_webhooks._processar")
def test_webhook_valido_agenda_processamento(mock_proc, db_session):
    ev = {"id": "evt_1", "type": "customer.subscription.created",
          "data": {"object": {"object": "subscription", "id": "sub_1"}}}
    with patch("app.api.routes_webhooks.stripe_gateway.construct_event",
               return_value=ev):
        with TestClient(app) as client:
            r = client.post("/webhooks/stripe", content=b"{}",
                            headers={"Stripe-Signature": "ok"})
    assert r.status_code == 200
    mock_proc.assert_called_once()
```

- [ ] **Step 3: Rodar e ver falhar/passar**

Run: `pytest tests/test_webhook_integration.py -v`
Expected: PASS (com o ajuste do Step 1)

- [ ] **Step 4: Aplicar rate limit no checkout**

```python
# app/api/routes_subscriptions.py (adicoes)
from fastapi import Request
from app.main import limiter


@router.post("/checkout", response_model=CheckoutOut)
@limiter.limit("10/minute")
def criar_checkout(request: Request, payload: CheckoutIn, db: Session = Depends(get_db)):
    ...
```

> `slowapi` exige o parâmetro `request: Request` na rota decorada.

- [ ] **Step 5: Rodar toda a suíte**

Run: `pytest -v`
Expected: PASS (tudo verde)

- [ ] **Step 6: Commit**

```bash
git add app/api/routes_subscriptions.py app/api/routes_webhooks.py tests/test_webhook_integration.py
git commit -m "Aplica rate limit no checkout e sessao propria no webhook"
```

---

### Task 13: Seed de planos, README e CI

**Files:**
- Create: `scripts/seed_plans.py`, `README.md`, `.github/workflows/ci.yml`
- Test: (manual) rodar o seed; CI valida lint + testes + audit

**Interfaces:**
- Consumes: `SessionLocal`, `Plan`.
- Produces: 2–3 planos no banco; documentação de execução; pipeline de CI.

- [ ] **Step 1: `scripts/seed_plans.py`**

```python
# scripts/seed_plans.py
# Cria os planos base. Idempotente: nao duplica se o price_id ja existir.
from sqlalchemy import select

from app.db import SessionLocal
from app.domain.models import Plan

PLANOS = [
    {"name": "Mensal", "stripe_price_id": "price_TROQUE_MENSAL",
     "amount_cents": 1990, "currency": "brl", "interval": "month"},
    {"name": "Anual", "stripe_price_id": "price_TROQUE_ANUAL",
     "amount_cents": 19900, "currency": "brl", "interval": "year"},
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
```

- [ ] **Step 2: `README.md`** (voz natural, primeira pessoa)

Conteúdo mínimo: o que é o projeto, stack, como rodar (`docker compose up -d`, `pip install -e ".[dev]"`, `alembic upgrade head`, `python -m scripts.seed_plans`, `uvicorn app.main:app --reload`), como testar webhooks com a Stripe CLI (`stripe listen --forward-to localhost:8000/webhooks/stripe` e onde colar o `whsec_`), como criar os `price_id` de teste no dashboard da Stripe, e como rodar os testes (`pytest`). Documentar as variáveis do `.env`.

- [ ] **Step 3: `.github/workflows/ci.yml`**

```yaml
name: CI
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    services:
      db:
        image: postgres:16
        env:
          POSTGRES_USER: clube
          POSTGRES_PASSWORD: clube
          POSTGRES_DB: clube
        ports: ["5432:5432"]
        options: >-
          --health-cmd pg_isready --health-interval 10s
          --health-timeout 5s --health-retries 5
    env:
      DATABASE_URL: postgresql+psycopg://clube:clube@localhost:5432/clube
      STRIPE_SECRET_KEY: sk_test_ci
      STRIPE_WEBHOOK_SECRET: whsec_ci
      STRIPE_PUBLISHABLE_KEY: pk_test_ci
      RESEND_API_KEY: re_ci
      RESEND_FROM: ci@exemplo.com
      CHECKOUT_SUCCESS_URL: http://localhost/ok
      CHECKOUT_CANCEL_URL: http://localhost/cancel
      ALLOWED_ORIGINS: '["http://localhost:3000"]'
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -e ".[dev]"
      - run: ruff check .
      - run: pytest -v
      - run: pip-audit
```

- [ ] **Step 4: Rodar o seed e a suíte localmente**

Run: `python -m scripts.seed_plans && pytest -v && ruff check .`
Expected: seed concluído, tudo verde.

- [ ] **Step 5: Commit**

```bash
git add scripts/ README.md .github/
git commit -m "Adiciona seed de planos, README e pipeline de CI"
```

---

## Self-Review

**Cobertura do spec:**
- §3 Arquitetura → Tasks 1–13 seguem a estrutura de pastas.
- §4 Modelo de dados → Task 3.
- §5 Máquina de estados → Task 4 (+ mapeamento evento→status na Task 9).
- §6 Fluxos (checkout/webhook/idempotência) → Tasks 8, 9, 11, 12.
- §7 E-mails → Task 6 (templates/mailer) + Task 9 (disparo/dedup).
- §8 Segurança: #1/#3 (Task 1 config), #2 (`.gitignore` já commitado + `.env.example`), #7 CORS (Task 11), #8 `extra="forbid"` (Task 10), #11 rate limit (Task 12), #13 SQLAlchemy (Tasks 3/5), #14 Pydantic (Task 10), #15 handler genérico (Task 11), #17 `response_model` (Tasks 10/11), #18 headers (Task 11), #20 `pip-audit` (Task 13). Grupos B/C são decisões de design (sem tarefa de código).
- §9 Estilo humanizado → Global Constraints + commits naturais em cada task.
- §10 Testes/execução → testes em todas as tasks; seed/README/CI na Task 13.

**Placeholders:** as duas "notas de implementação" (background session na Task 11, resolvida na Task 12; README descritivo na Task 13) são intencionais e resolvidas dentro do plano — não são lacunas.

**Consistência de tipos:** `SubscriptionStatus`/`EmailType` (Task 3) usados igual em 4/5/6/9; assinaturas de repos (Task 5) batem com chamadas em 8/9/11; `start_checkout`/`handle`/`render`/`construct_event` consistentes entre definição e uso.
