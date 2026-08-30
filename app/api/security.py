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

# Swagger/Redoc precisam carregar assets do cdn.jsdelivr.net e rodar script/style
# inline, entao o default-src 'none' quebraria /docs. Relaxa so nessas rotas.
_DOCS_CSP = (
    "default-src 'self'; "
    "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: https://cdn.jsdelivr.net; "
    "font-src 'self' data: https://cdn.jsdelivr.net"
)


def _is_docs_path(path: str) -> bool:
    return path.startswith(("/docs", "/redoc")) or path == "/openapi.json"


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        for k, v in _HEADERS.items():
            response.headers.setdefault(k, v)
        if _is_docs_path(request.url.path):
            response.headers["Content-Security-Policy"] = _DOCS_CSP
        if "server" in response.headers:
            del response.headers["server"]
        return response
