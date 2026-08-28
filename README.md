# Clube de Assinaturas

Um projeto de portfólio: uma API de assinaturas recorrentes que usa a Stripe
como gateway de pagamento. O fluxo é o clássico de SaaS — o cliente escolhe
um plano, paga numa página hospedada pela própria Stripe (a gente nunca vê
número de cartão) e a aplicação reage aos **webhooks** para manter o status
da assinatura em dia e disparar os e-mails automáticos (boas-vindas, recibo,
falha de pagamento, cancelamento).

O que eu queria demonstrar aqui não é uma feature nova, é rigor em coisas que
todo sistema de pagamento real precisa acertar: processamento de webhook
**idempotente**, verificação de assinatura, uma **máquina de estados**
explícita pra assinatura (nada de `status = "active"` espalhado pelo código)
e uma arquitetura em camadas onde a Stripe é só um detalhe de infraestrutura,
não algo que vaza pro domínio.

Não é (e não pretende ser) um produto pronto pra produção — não tem login de
cliente, painel admin, fila de mensageria. É uma base pequena e bem testada.

## Stack

- **Python 3.12+** / FastAPI / Pydantic v2
- **SQLAlchemy 2.0** (estilo `Mapped`/`mapped_column`) + Alembic pras migrations
- **PostgreSQL** em produção/CI; **SQLite** funciona liso em dev local (ver abaixo)
- **Stripe** (modo teste) — Checkout hospedado + webhooks
- **Resend** pra e-mail transacional, atrás de uma abstração `Mailer` (com um
  `FakeMailer` usado nos testes, sem bater na rede)
- **slowapi** pra rate limit
- **pytest** + `httpx` pros testes, `ruff` pro lint

## Como rodar

### 1. Instalar as dependências

```bash
python -m venv .venv
.venv\Scripts\activate    # (no Linux/Mac: source .venv/bin/activate)
pip install -e ".[dev]"
```

### 2. Banco de dados

Tem duas opções aqui, dependendo do que for mais conveniente:

**Opção A — Postgres via Docker (mais fiel à produção/CI):**

```bash
docker compose up -d
cp .env.example .env
```

O `.env.example` já vem com a `DATABASE_URL` apontando pro Postgres do
`docker-compose.yml`. Pra essa opção você precisa também do extra
`postgres` (traz o driver `psycopg`):

```bash
pip install -e ".[dev,postgres]"
```

**Opção B — SQLite, sem Docker nenhum:**

Se você só quer subir a API pra mexer, o SQLite resolve — é o que eu uso no
dia a dia de desenvolvimento. Não precisa de driver extra, o `sqlite3` já
vem com o Python. Basta um `.env` assim:

```
DATABASE_URL=sqlite:///./dev.db
```

(copie o `.env.example` e troque só essa linha — o resto dos placeholders
serve igual pras duas opções).

Com qualquer uma das duas, aplique as migrations e semeie os planos:

```bash
alembic upgrade head
python -m scripts.seed_plans
```

O seed cria dois planos (Mensal e Anual) com `stripe_price_id` de
placeholder (`price_TROQUE_MENSAL` / `price_TROQUE_ANUAL`) — é idempotente,
então rodar de novo não duplica nada. Antes de testar um checkout de
verdade, troque esses ids pelos seus (veja a seção sobre a Stripe CLI mais
abaixo).

### 3. Subir a API

```bash
uvicorn app.main:app --reload
```

A API sobe em `http://localhost:8000`. `/health` responde `{"status": "ok"}`
se estiver tudo certo, e `/docs` tem o Swagger de graça (cortesia do
FastAPI).

## Testando webhooks localmente com a Stripe CLI

Webhook é o coração técnico do projeto, então vale a pena testar de
verdade, não só confiar nos testes automatizados. Com a
[Stripe CLI](https://docs.stripe.com/stripe-cli) instalada e logada
(`stripe login`):

```bash
stripe listen --forward-to localhost:8000/webhooks/stripe
```

Esse comando encaminha os eventos da sua conta de teste pro seu
`localhost` e, na saída, mostra uma linha do tipo:

```
Ready! Your webhook signing secret is whsec_xxxxxxxxxxxxxxxxxxxxx (^C to quit)
```

Esse `whsec_...` é o `STRIPE_WEBHOOK_SECRET` do seu `.env` — cole ele lá
(precisa reiniciar o `uvicorn` depois, já que o Pydantic Settings lê o
`.env` só na subida). Sem esse secret certo, a verificação de assinatura no
`stripe_gateway` rejeita o evento com 400 — o que, aliás, é o comportamento
correto: eu prefiro rejeitar um evento suspeito a processar sem checar quem
mandou.

Com o `stripe listen` rodando, dá pra disparar eventos de teste manualmente
num terceiro terminal, por exemplo:

```bash
stripe trigger checkout.session.completed
stripe trigger invoice.payment_failed
```

ou simplesmente fazer um checkout de verdade (modo teste) chamando
`POST /subscriptions/checkout` e completando o pagamento com um dos
[cartões de teste da Stripe](https://docs.stripe.com/testing) — o
`4242 4242 4242 4242` funciona pra qualquer data futura e qualquer CVC.

### Criando os `price_id` de teste

Os planos do seed apontam pra `price_id`s fictícios. Pra fazer um checkout
de verdade funcionar, crie os produtos/preços no
[dashboard da Stripe](https://dashboard.stripe.com/test/products) (em modo
teste!): produto "Mensal" com preço recorrente mensal, produto "Anual" com
preço recorrente anual. Copie o `price_...` de cada um e atualize a tabela
`PLANOS` em `scripts/seed_plans.py` (ou dá pra editar direto no banco) antes
de rodar o seed de novo.

## Rodando os testes

```bash
python -m pytest -v
```

A suíte inteira roda em SQLite em memória, sem precisar de Docker nem de
rede — os testes de Stripe usam mocks do SDK e os de e-mail usam o
`FakeMailer`, então nada sai da sua máquina.

Lint:

```bash
ruff check .
```

## Variáveis de ambiente

Tudo lido via `pydantic-settings` a partir do `.env` (veja `.env.example`
pro template com Postgres, ou a seção acima pra rodar com SQLite):

| Variável | Pra que serve |
|---|---|
| `DATABASE_URL` | string de conexão SQLAlchemy. `sqlite:///./dev.db` local, `postgresql+psycopg://...` em Postgres |
| `STRIPE_SECRET_KEY` | chave secreta da Stripe (`sk_test_...` em teste) — só usada no servidor |
| `STRIPE_WEBHOOK_SECRET` | secret pra verificar a assinatura do webhook (`whsec_...`, vem do `stripe listen` local ou do endpoint configurado no dashboard) |
| `STRIPE_PUBLISHABLE_KEY` | chave pública (`pk_test_...`) — a única que pode ir pro front-end |
| `RESEND_API_KEY` | chave da API do Resend pro envio de e-mail |
| `RESEND_FROM` | endereço de remetente dos e-mails transacionais |
| `CHECKOUT_SUCCESS_URL` | pra onde a Stripe redireciona depois de um pagamento bem-sucedido |
| `CHECKOUT_CANCEL_URL` | pra onde redireciona se o cliente cancelar o checkout |
| `ALLOWED_ORIGINS` | lista JSON de origens liberadas no CORS (ex: `["http://localhost:3000"]`) |
| `APP_ENV` | só um marcador de ambiente (`dev`/`prod`), não muda comportamento por si só |

## Limitações conhecidas / próximos passos

**Entrega de e-mail é best-effort, sem retry.** O webhook responde 200 pra
Stripe assim que a transição de estado é persistida, e só depois disso o
e-mail é disparado dentro de uma `BackgroundTask` do FastAPI. Isso é
proposital — quero que a Stripe considere o evento entregue rápido e não
fique retentando por causa de algo secundário como um e-mail — mas tem um
efeito colateral: se o Resend estiver fora do ar naquele instante, o e-mail
simplesmente não sai, e como a resposta HTTP já foi 200, a Stripe não vai
reenviar o webhook pra dar outra chance. O `EmailLog` registra o que foi
enviado (e evita duplicar em caso de reprocessamento do mesmo evento), mas
não existe hoje um mecanismo que tente de novo um envio que falhou.

Pra um cenário de produção de verdade, o próximo passo natural seria tirar
esse efeito colateral do caminho síncrono do webhook e jogar numa fila de
verdade (Celery + Redis, ou similar) com retry e backoff — inclusive pros
outros efeitos colaterais, não só e-mail. Deixei isso de fora aqui de
propósito: era escopo suficiente pra esse projeto sem entrar numa peça de
infra extra (broker, worker, monitoramento de fila) que não muda o que eu
queria mostrar sobre webhook e máquina de estados. Ficou marcado como decisão
consciente, não como algo que passou despercebido.

## Endpoints

- `GET /health` — healthcheck
- `GET /plans` — lista os planos ativos
- `POST /subscriptions/checkout` — inicia uma assinatura, retorna a URL do Checkout
- `GET /subscriptions/{id}` — consulta o status de uma assinatura
- `POST /webhooks/stripe` — recebe os eventos da Stripe
