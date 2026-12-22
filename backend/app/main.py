from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router
from app.core.config import Settings


def create_app() -> FastAPI:
    settings = Settings()
    app = FastAPI(title="SemesterFlow AI", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[str(url).rstrip("/") for url in settings.cors_allowed_origins],
        allow_methods=["GET"],
    )
    app.include_router(router)
    return app
