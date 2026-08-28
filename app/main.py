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
