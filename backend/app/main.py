import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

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
    app.include_router(router)
    return app


logging.basicConfig(level=logging.INFO)
app = create_app()
