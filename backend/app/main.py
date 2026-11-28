from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import auth_router, load_calibrations, router, websocket_router
from app.config import settings
from app.database.database import create_tables
from app.services.monitoring_service import monitoring_service

logging.basicConfig(level=logging.INFO)
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
FRONTEND_INDEX = FRONTEND_DIST / "index.html"


@asynccontextmanager
async def lifespan(_: FastAPI):
    await create_tables()
    await load_calibrations()
    yield
    monitoring_service.close()


app = FastAPI(title="SmartSitting API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(router)
app.include_router(websocket_router)

if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="frontend-assets")


@app.get("/health")
async def health():
    return {"status": "ok", "monitoring": monitoring_service.get_status()}


@app.get("/", include_in_schema=False)
async def frontend_index():
    if not FRONTEND_INDEX.is_file():
        raise HTTPException(status_code=404, detail="Frontend build not found.")
    return FileResponse(FRONTEND_INDEX)


@app.get("/{path:path}", include_in_schema=False)
async def frontend_routes(path: str):
    if (
        path in {"api", "ws", "assets"}
        or path.startswith(("api/", "ws/", "assets/"))
        or Path(path).suffix
    ):
        raise HTTPException(status_code=404, detail="Not found.")
    if not FRONTEND_INDEX.is_file():
        raise HTTPException(status_code=404, detail="Frontend build not found.")
    return FileResponse(FRONTEND_INDEX)
