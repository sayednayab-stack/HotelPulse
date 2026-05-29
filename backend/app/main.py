"""HotelPulse — FastAPI application entry point."""

import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import RedirectResponse
from loguru import logger
from sqlalchemy import text

from app.config import settings
from app.database import engine, async_session_factory
from app.scheduler import start_scheduler, stop_scheduler
from app.ws_manager import ws_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle. DB migrations are handled by Alembic."""
    # Start the background scheduler for automatic signal polling
    start_scheduler()
    yield
    # Gracefully shut down the scheduler and DB engine
    stop_scheduler()
    await engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# GZip responses over 1 KB
app.add_middleware(GZipMiddleware, minimum_size=1024)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    req_id = str(uuid.uuid4())[:8]
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - start) * 1000, 1)
    logger.info(
        f"[{req_id}] {request.method} {request.url.path} "
        f"→ {response.status_code} ({elapsed_ms} ms)"
    )
    response.headers["X-Request-ID"] = req_id
    return response


@app.get("/", include_in_schema=False)
async def root():
    return RedirectResponse(url="/docs")


@app.get("/health")
async def health_check():
    db_ok = False
    try:
        async with async_session_factory() as session:
            await session.execute(text("SELECT 1"))
        db_ok = True
    except Exception as exc:
        logger.warning(f"Health DB ping failed: {exc}")

    status = "ok" if db_ok else "degraded"
    return {
        "status": status,
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "db": "ok" if db_ok else "unreachable",
    }


# WebSocket endpoint for real-time signals
from fastapi import WebSocket, WebSocketDisconnect  # noqa: E402


@app.websocket("/ws/signals")
async def signals_websocket(websocket: WebSocket):
    """WebSocket endpoint — clients connect here to receive real-time signal pushes."""
    conn_id = await ws_manager.connect(websocket)
    try:
        # Keep the connection open; the client can send pings if needed
        while True:
            data = await websocket.receive_text()
            # Clients can send {"type": "ping"} to keep alive
            if data == '{"type":"ping"}':
                await websocket.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        pass
    finally:
        ws_manager.disconnect(conn_id)


# Import & register routers
from app.api import alerts, bookings, forecasts, signals, properties, analytics  # noqa: E402
from app.api import intelligence as intelligence_api  # noqa: E402

app.include_router(alerts.router, prefix=settings.API_PREFIX)
app.include_router(bookings.router, prefix=settings.API_PREFIX)
app.include_router(forecasts.router, prefix=settings.API_PREFIX)
app.include_router(signals.router, prefix=settings.API_PREFIX)
app.include_router(properties.router, prefix=settings.API_PREFIX)
app.include_router(analytics.router, prefix=settings.API_PREFIX)
app.include_router(intelligence_api.router, prefix=settings.API_PREFIX)
