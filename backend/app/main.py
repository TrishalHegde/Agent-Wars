"""FastAPI application entrypoint for Agent Wars backend."""

import os
import time
from collections import defaultdict
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.api.auth_routes import router as auth_router
from app.api.pvp_routes import router as pvp_router
from app.api.admin_routes import router as admin_router
from app.api.tournament_routes import router as tournament_router
from app.api.participant_routes import router as participant_router
from app.api.ws import ws_router
from app.config import ASSETS_DIR, ROOT_DIR
from app.engine.game_manager import GameManager
from app.storage.postgres_repo import PostgresRepository
from app.storage.repository import StorageRepository
from app.storage.sqlite_repo import SQLiteRepository


def _load_env() -> None:
    load_dotenv(ROOT_DIR / ".env")
    load_dotenv(ROOT_DIR / "backend" / ".env")
    load_dotenv()


def create_app(repo: StorageRepository | None = None) -> FastAPI:
    _load_env()
    app = FastAPI(title="Agent Wars API", version="1.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Lightweight sliding-window rate limiter + security headers (WS-09)
    rate_buckets: dict[str, list[float]] = defaultdict(list)

    @app.middleware("http")
    async def security_and_rate_limit(request: Request, call_next):
        client_ip = request.client.host if request.client else "local"
        if request.url.path.startswith("/api/auth/"):
            now = time.monotonic()
            hits = [t for t in rate_buckets[client_ip] if now - t < 60.0]
            if len(hits) >= 60:
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many authentication requests. Please wait a minute."},
                )
            hits.append(now)
            rate_buckets[client_ip] = hits

        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    if repo is not None:
        storage: StorageRepository = repo
    else:
        db_url = os.getenv("DATABASE_URL", "").strip()
        storage = PostgresRepository(db_url) if db_url else SQLiteRepository()

    app.state.repo = storage
    app.state.game_manager = GameManager(storage)

    app.include_router(api_router)
    app.include_router(auth_router)
    app.include_router(pvp_router)
    app.include_router(admin_router)
    app.include_router(tournament_router)
    app.include_router(participant_router)
    app.include_router(ws_router)

    if ASSETS_DIR.exists():
        app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

    return app


app = create_app()

