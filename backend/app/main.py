"""FastAPI application entrypoint for Agent Wars backend."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.api.auth_routes import router as auth_router
from app.api.pvp_routes import router as pvp_router
from app.api.ws import ws_router
from app.config import ASSETS_DIR
from app.engine.game_manager import GameManager
from app.storage.sqlite_repo import SQLiteRepository


def create_app(repo: SQLiteRepository | None = None) -> FastAPI:
    app = FastAPI(title="Agent Wars API", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    storage = repo or SQLiteRepository()
    app.state.repo = storage
    app.state.game_manager = GameManager(storage)

    app.include_router(api_router)
    app.include_router(auth_router)
    app.include_router(pvp_router)
    app.include_router(ws_router)

    if ASSETS_DIR.exists():
        app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

    return app


app = create_app()

