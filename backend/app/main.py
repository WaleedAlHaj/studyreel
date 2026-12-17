import logging
import re
import secrets

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.config import Settings
from app.db import make_engine
from app.providers.base import AnalysisProvider


def create_app(settings: Settings | None = None, provider: AnalysisProvider | None = None) -> FastAPI:
    """App factory: tests pass in their own settings and a fake provider."""
    settings = settings or Settings.from_env()
    if provider is None and settings.gemini_api_key:
        from app.providers.gemini import GeminiProvider
        provider = GeminiProvider(settings.gemini_api_key, settings.gemini_model, settings.gemini_chat_model,
                                  settings.gemini_fallback_model)

    app = FastAPI(title="StudyReel API")
    app.state.settings = settings
    app.state.engine = make_engine(settings.data_dir)
    app.state.provider = provider
    app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])
    _add_visitor_cookie(app, secure=settings.public_mode)
    app.include_router(router)
    # On the public site the same server also serves the website, so there's one address.
    if settings.frontend_dir and settings.frontend_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")
    return app


VISITOR_COOKIE = "studyreel_visitor"
_VISITOR_ID = re.compile(r"^[0-9a-f]{32}$")


def _add_visitor_cookie(app: FastAPI, secure: bool) -> None:
    """Gives every browser a random anonymous id (no sign-up), used to keep lectures private to it."""
    @app.middleware("http")
    async def visitor(request: Request, call_next):
        existing = request.cookies.get(VISITOR_COOKIE, "")
        visitor_id = existing if _VISITOR_ID.match(existing) else secrets.token_hex(16)
        request.state.visitor = visitor_id
        response = await call_next(request)
        if visitor_id != existing:
            response.set_cookie(VISITOR_COOKIE, visitor_id, max_age=60 * 60 * 24 * 365,
                                httponly=True, samesite="lax", secure=secure)
        return response


logging.basicConfig(level=logging.INFO)
app = create_app()
