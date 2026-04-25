from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import BASE_DIR, settings
from app.db import check_db_connection, engine
from app.logging import setup_logging

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    setup_logging()
    logger.info("app_starting", env=settings.env, debug=settings.debug)
    yield
    await engine.dispose()
    logger.info("app_shutdown")


app = FastAPI(
    title="ClientFlow",
    description="AI-ready ops automation for small businesses",
    version="0.1.0",
    docs_url="/docs" if settings.debug else None,
    redoc_url=None,
    lifespan=lifespan,
)

# Static files
static_dir = BASE_DIR / "app" / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------

@app.get("/healthz")
async def health_check() -> JSONResponse:
    db_ok = await check_db_connection()
    status = "healthy" if db_ok else "degraded"
    code = 200 if db_ok else 503
    return JSONResponse(
        status_code=code,
        content={
            "status": status,
            "database": "connected" if db_ok else "unreachable",
            "version": "0.1.0",
        },
    )


# ---------------------------------------------------------------------------
# Error handlers
# ---------------------------------------------------------------------------

@app.exception_handler(404)
async def not_found_handler(request: Request, exc: Exception) -> HTMLResponse:
    return HTMLResponse(
        content="""
        <!DOCTYPE html>
        <html><head><title>Page not found — ClientFlow</title>
        <style>body{font-family:system-ui;max-width:600px;margin:80px auto;padding:0 20px}
        h1{color:#0f172a}a{color:#2563eb}</style></head>
        <body><h1>Page not found</h1>
        <p>The page you're looking for doesn't exist or has been moved.</p>
        <p><a href="/">Back to dashboard</a></p></body></html>
        """,
        status_code=404,
    )


@app.exception_handler(403)
async def forbidden_handler(request: Request, exc: Exception) -> HTMLResponse:
    return HTMLResponse(
        content="""
        <!DOCTYPE html>
        <html><head><title>Access denied — ClientFlow</title>
        <style>body{font-family:system-ui;max-width:600px;margin:80px auto;padding:0 20px}
        h1{color:#0f172a}a{color:#2563eb}</style></head>
        <body><h1>Access denied</h1>
        <p>You don't have permission to view this page. If you think this is a mistake,
        ask your account owner or admin to check your role.</p>
        <p><a href="/">Back to dashboard</a></p></body></html>
        """,
        status_code=403,
    )


@app.exception_handler(500)
async def server_error_handler(request: Request, exc: Exception) -> HTMLResponse:
    logger.error("unhandled_error", path=request.url.path, exc_info=exc)
    return HTMLResponse(
        content="""
        <!DOCTYPE html>
        <html><head><title>Something went wrong — ClientFlow</title>
        <style>body{font-family:system-ui;max-width:600px;margin:80px auto;padding:0 20px}
        h1{color:#0f172a}a{color:#2563eb}</style></head>
        <body><h1>Something went wrong</h1>
        <p>We hit an unexpected error. This has been logged and we'll look into it.</p>
        <p>If this keeps happening, contact support.</p>
        <p><a href="/">Back to dashboard</a></p></body></html>
        """,
        status_code=500,
    )
