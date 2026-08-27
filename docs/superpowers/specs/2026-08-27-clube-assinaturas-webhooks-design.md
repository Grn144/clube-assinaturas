# Clube de Assinaturas com Webhooks — Design

**Data:** 2026-08-27
**Status:** aprovado para planejamento
**Objetivo do projeto:** portfólio / aprendizado

## 1. Visão geral

API que gerencia assinaturas recorrentes usando a Stripe como gateway. O
cliente inicia uma assinatura, paga numa página hospedada pela Stripe, e o
sistema reage aos **webhooks** da Stripe para manter o status da assinatura
atualizado e disparar **e-mails automáticos** (boas-vindas, recibo de
cobrança, falha de pagamento, cancelamento).

O diferencial técnico que o projeto demonstra:

- Processamento de webhooks **idempotente** e com verificação de assinatura.
- **Máquina de estados** de assinatura validada pela aplicação.
- **Arquitetura em camadas** com dependências apontando para dentro.
- Postura de **segurança** explícita (ver seção 8).

Não é um produto para produção real; é uma base limpa e demonstrável.

## 2. Decisões

| Tema | Decisão |
|------|---------|
| Stack | Python + FastAPI + Pydantic |
| Banco | PostgreSQL + SQLAlchemy 2.0 + Alembic (Docker) |
| Gateway | Stripe (modo teste), fluxo de **Checkout hospedado** |
| E-mail | Resend (real, modo teste) via abstração `Mailer` + `FakeMailer` nos testes |
| Assíncrono | `BackgroundTasks` do FastAPI (sem fila externa) |
| Auth | **Sem autenticação** — cliente identificado por e-mail |

### Não-objetivos (YAGNI)

- Sem login de cliente, senha ou sessão.
- Sem fila externa (Celery/Redis).
- Sem upload de arquivos.
- Sem painel administrativo.

## 3. Arquitetura

Camadas com dependências apontando sempre "para dentro" (`routers` →
`services` → `repositories`/`adapters`; a lógica de negócio não conhece HTTP
nem detalhes do SDK da Stripe além do que o `stripe_gateway` expõe).

```
projeto_pagamentos/
├── app/
│   ├── main.py                      # cria FastAPI, monta routers, middlewares
│   ├── config.py                    # settings via pydantic-settings (.env)
│   ├── db.py                        # engine, session, Base
│   ├── api/
│   │   ├── routes_plans.py          # GET /plans
│   │   ├── routes_subscriptions.py  # POST /subscriptions/checkout, GET /subscriptions/{id}
│   │   └── routes_webhooks.py       # POST /webhooks/stripe
│   ├── domain/
│   │   ├── models.py                # entidades SQLAlchemy
│   │   ├── enums.py                 # SubscriptionStatus
│   │   └── state_machine.py         # transições válidas + apply_transition
│   ├── services/
│   │   ├── subscription_service.py  # assinar, ativar, cancelar
│   │   └── webhook_service.py       # evento Stripe → transição + e-mail
│   ├── repositories/
│   │   ├── subscription_repo.py
│   │   └── processed_event_repo.py  # idempotência
│   ├── adapters/
│   │   ├── stripe_gateway.py        # wrapper do SDK (Checkout, verify signature)
│   │   └── mailer/
│   │       ├── base.py              # Protocol Mailer
│   │       ├── resend_mailer.py     # adapter real
│   │       └── fake_mailer.py       # adapter para testes
│   └── emails/
│       └── templates.py             # render dos e-mails
├── alembic/                         # migrations
├── tests/
├── docker-compose.yml               # Postgres
├── .env.example
├── pyproject.toml
└── README.md
```

## 4. Modelo de dados

Entidades (SQLAlchemy 2.0, `Mapped`/`mapped_column`):

- **Plan** — `id`, `name`, `stripe_price_id`, `amount_cents`, `currency`,
  `interval` (`month`/`year`), `active`. Seed de 2–3 planos.
- **Customer** — `id`, `email` (único), `stripe_customer_id`, `created_at`.
  Único PII armazenado é o e-mail.
- **Subscription** — `id`, `customer_id` (FK), `plan_id` (FK),
  `stripe_subscription_id`, `status` (enum), `current_period_end`,
  `created_at`, `updated_at`.
- **ProcessedEvent** — `stripe_event_id` (único), `type`, `processed_at`.
  Coração da idempotência de eventos.
- **EmailLog** — `id`, `customer_id`, `type`, `to`, `provider_message_id`,
  `status`, `created_at`. Auditoria + idempotência de e-mail.

## 5. Máquina de estados

`SubscriptionStatus`: `pending`, `active`, `past_due`, `canceled`,
`incomplete_expired`.

```
                    checkout.session.completed / subscription.created
   [pending] ───────────────────────────────────────────────► [active]
      │                                                          │  │
      │ (checkout expira)                                        │  │ invoice.payment_failed
      ▼                                                          │  ▼
  [incomplete_expired]                                           │ [past_due]
                                                                 │  │  │
                          invoice.paid ◄────────────────────────┘  │  │ invoice.paid (recupera)
                                                                    │  └──────────────► [active]
                                    customer.subscription.deleted   │
   [active]/[past_due] ─────────────────────────────────────────────► [canceled]
```

- `state_machine.apply_transition(status_atual, evento)` valida a transição.
  Transições inválidas são rejeitadas (erro tratado, estado não corrompido,
  caso logado).
- Um evento atrasado/fora de ordem que não produz transição válida é
  ignorado sem corromper o estado.

Gatilhos de e-mail por transição:

| Transição | E-mail |
|-----------|--------|
| primeira vez → `active` | boas-vindas |
| `invoice.paid` recorrente | recibo de cobrança |
| → `past_due` | falha de pagamento |
| → `canceled` | cancelamento |

## 6. Fluxos

### 6.1 Assinatura (caminho feliz)

1. `POST /subscriptions/checkout` `{email, plan_id}`:
   - acha/cria `Customer` (por e-mail) e cria/reusa `stripe_customer_id`;
   - cria uma **Stripe Checkout Session** (`mode=subscription`) via
     `stripe_gateway`;
   - grava `Subscription` local em `pending`;
   - responde `{checkout_url}`.
2. Cliente paga na página hospedada da Stripe. **Nós não vemos cartão.**
3. Stripe chama `POST /webhooks/stripe`.

### 6.2 Webhook (núcleo técnico)

```
POST /webhooks/stripe
  1. lê corpo RAW + header Stripe-Signature
  2. stripe_gateway.verify(raw, sig, WEBHOOK_SECRET)   → 400 se inválido
  3. se ProcessedEvent(event.id) existe → return 200 (não reprocessa)
  4. webhook_service.handle(event):
        - mapeia tipo de evento → transição
        - state_machine.apply_transition(...)
        - persiste status + ProcessedEvent(event.id) na MESMA transação
        - agenda e-mail via BackgroundTasks (se EmailLog ainda não registrou)
  5. return 200 rápido
```

Eventos tratados: `checkout.session.completed`,
`customer.subscription.created`, `invoice.paid`,
`invoice.payment_failed`, `customer.subscription.deleted`. Demais eventos:
`200` e registra como processado.

### 6.3 Garantias

- **Idempotência dupla:** `ProcessedEvent` (evento) + `EmailLog` (e-mail).
- **Atomicidade:** transição + `ProcessedEvent` na mesma transação; falha →
  nada gravado → Stripe faz retry.
- **Fora de ordem:** máquina de estados protege contra eventos atrasados.

### 6.4 Endpoints

- `GET /plans` — lista planos ativos (`response_model` enxuto)
- `POST /subscriptions/checkout` — inicia assinatura
- `GET /subscriptions/{id}` — consulta status
- `POST /webhooks/stripe` — recebe eventos
- `GET /health` — healthcheck

## 7. E-mails

- Abstração `Mailer` (`Protocol`): `send(to, subject, html) -> message_id`.
  Adapters: `ResendMailer` (real, modo teste) e `FakeMailer` (em memória).
- Disparo dentro de `BackgroundTasks`, **após** o commit da transição.
- Antes de enviar, checa `EmailLog` — não repete e-mail já enviado para
  aquele evento.
- Templates em `emails/templates.py` (HTML inline simples, sem engine
  pesada): boas-vindas, recibo, falha de pagamento, cancelamento.
- Cada envio grava `EmailLog` (`provider_message_id`, status).

## 8. Segurança (checklist dos 20 itens)

### Grupo A — aplicam direto, entram no código

| # | Item | Medida |
|---|------|--------|
| 1 | Esconder API Keys | `pydantic-settings` lê de `.env`; nada hardcoded. |
| 2 | Limpar secrets do Git | `.gitignore` desde o commit 1; `.env.example` só com placeholders; hook opcional `gitleaks`. Repo novo → nenhum secret no histórico. |
| 3 | Public vs Secret Key | Publishable key é a única exposta ao cliente; secret key só no servidor; Postgres não exposto publicamente. |
| 7 | Restringir acessos | CORS travado; usuário do Postgres com grants mínimos (sem SUPERUSER). |
| 8 | Bloquear Mass Assignment | Schemas Pydantic de entrada com whitelist + `extra="forbid"`; input ≠ modelo ORM; cliente nunca seta `status`/`id`/`stripe_customer_id`. |
| 11 | Rate limit | `slowapi` por IP no checkout; webhook com limite generoso (retries legítimos). |
| 13 | Queries parametrizadas | SQLAlchemy parametriza; zero SQL com f-string. |
| 14 | Validação de inputs | Pydantic (`EmailStr`, limites, `extra="forbid"`). |
| 15 | Não vazar conteúdo | Exception handler global → mensagem genérica; stack trace só no log; nunca logar secrets. |
| 17 | Trim respostas de API | `response_model` explícito; nunca serializar ORM cru. |
| 18 | Security headers | Middleware: HSTS, `X-Content-Type-Options`, `X-Frame-Options`, CSP, `Referrer-Policy`; remove header `Server`. |
| 20 | Scan de dependências | `pip-audit` no CI + Dependabot; versões pinadas. |

### Grupo B — cobertos por decisão de design

| # | Item | Cobertura |
|---|------|-----------|
| 5 | Criptografia de dados | Não armazenamos cartão (Stripe tokeniza); só e-mail + IDs. TLS em trânsito. |
| 12 | Bot protection | Pagamento na página hospedada da Stripe (Stripe Radar); nosso lado: rate limit. |
| 16 | Restringir uploads | Projeto sem upload → sem superfície. |
| 19 | Forçar HTTPS | HTTPS + HSTS no deploy; local via Stripe CLI. |

### Grupo C — sem superfície neste escopo (documentados)

Decisão: manter **sem auth**. Portanto:

| # | Item | Situação |
|---|------|----------|
| 4 | Ativar RLS | RLS tem valor quando clientes acessam o banco direto (Supabase). Aqui todo acesso passa pela API com um único role → autorização vive na camada de serviço. Equivalente entregue: role de banco com privilégios mínimos (#7). Não aplicável ao modelo de acesso. |
| 6 | Auth server-side | "Auth server-side" real do projeto = verificação de assinatura do webhook. Sem login de cliente. |
| 9 | Proteger cookies | API stateless, sem sessão/cookie. Sem superfície. |
| 10 | Hash nas senhas | Não guardamos senha. Sem superfície. |

## 9. Estilo de código (código humanizado)

Requisito explícito: o código deve parecer escrito por uma pessoa, não
gerado por IA.

- Comentários em português, **escassos**, explicando o "porquê" e não o
  óbvio. Sem docstring em toda função trivial.
- Sem verbosidade artificial, sem emoji em código, sem frases de assistente
  ("Aqui está..."). Nomes naturais.
- **Commits incrementais** com mensagens naturais — não um único commit
  gigante com o projeto pronto.
- Imperfeições realistas e algum `TODO` honesto onde faz sentido.
- README em primeira pessoa, voz natural.
- Estilo pessoal consistente ao longo do projeto.

## 10. Testes e execução

### Testes (pytest)

- Unitários da `state_machine` (transições válidas/inválidas) — sem I/O.
- Serviços com `FakeMailer` + Stripe mockado (sem rede).
- Webhook end-to-end com `TestClient`: payload assinado → verifica
  transição + e-mail + idempotência (mesmo evento 2x = 1 efeito).
- Banco de teste isolado (transação com rollback).

### Como rodar (detalhado no README)

1. `docker compose up -d` (Postgres)
2. `alembic upgrade head`
3. `uvicorn app.main:app --reload`
4. Webhook local: `stripe listen --forward-to localhost:8000/webhooks/stripe`
   (Stripe CLI) — README explica como obter o `whsec_...`.
5. `.env.example` documentado.

### Entregáveis

Código + migrations + testes + `README.md` + `docker-compose.yml` +
`.env.example` + CI (GitHub Actions: lint + testes + `pip-audit`).
