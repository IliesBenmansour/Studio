"""Host vérifié sur toutes les requêtes (un site externe ne peut pas se faire passer pour Studio),
Origin exigé sur tout ce qui modifie quelque chose."""
from starlette.responses import JSONResponse

from . import config

SAFE = {"GET", "HEAD"}
CSP = ("default-src 'self'; img-src 'self' blob: data:; media-src 'self' blob:; "
       "style-src 'self' 'unsafe-inline'; font-src 'self'; connect-src 'self'; "
       "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


class Guard:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            if scope["type"] == "lifespan":
                await self.app(scope, receive, send)
            return
        h = [(k.lower(), v.decode("latin-1")) for k, v in scope["headers"]]
        hosts = [v for k, v in h if k == b"host"]
        origins = [v for k, v in h if k == b"origin"]
        if hosts != [f"{config.HOST}:{config.PORT}"]:
            return await JSONResponse({"detail": "Adresse refusée."}, 403)(scope, receive, send)
        if scope["method"] not in SAFE and origins != [config.origin()]:
            return await JSONResponse({"detail": "Origine refusée."}, 403)(scope, receive, send)

        async def wrapped(msg):
            if msg["type"] == "http.response.start":
                msg["headers"] = list(msg.get("headers", [])) + [
                    (b"content-security-policy", CSP.encode()), (b"x-content-type-options", b"nosniff"),
                    (b"referrer-policy", b"no-referrer")]
                if scope["path"].startswith("/api/"):
                    msg["headers"].append((b"cache-control", b"no-store"))
            await send(msg)
        await self.app(scope, receive, wrapped)
