from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import load_calibrations, router, websocket_router
from app.config import settings
from app.database.database import create_tables
from app.services.monitoring_service import monitoring_service

logging.basicConfig(level=logging.INFO)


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
app.include_router(router)
app.include_router(websocket_router)


@app.get("/health")
async def health():
    return {"status": "ok", "monitoring": monitoring_service.get_status()}
