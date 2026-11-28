import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from mysql.connector import Error as MySQLError
from starlette.exceptions import HTTPException

from app.api.admin.routes import router as admin_router
from app.api.routes import router
from app.config import Config, get_config
from app.db.db_connector import DBConnector
from app.logger import Logger, request_id


def create_app(config: Config | None = None, db=None):
    config = config or get_config()
    logger = Logger("Application", "application.log", config)
    requests = Logger("Requests", "requests.log", config)

    @asynccontextmanager
    async def lifespan(app):
        logger.Info("API started")
        yield
        logger.Info("API stopped")

    app = FastAPI(title=config.get("APP_NAME"), lifespan=lifespan)
    app.state.config = config
    app.state.db = db if db is not None else DBConnector(config)

    @app.middleware("http")
    async def protect_requests(request: Request, call_next):
        # The Vite/reverse proxy keeps requests same-origin. Reject cross-site mutations,
        # including login CSRF; no permissive cross-origin credentials configuration.
        correlation = uuid.uuid4().hex
        context = request_id.set(correlation)
        started = time.perf_counter()
        status = 500
        try:
            is_admin = request.url.path == "/api/admin" or request.url.path.startswith(
                "/api/admin/"
            )
            origin = config.get("ADMIN_ORIGIN") if is_admin else config.get("APP_ORIGIN")
            if request.method not in {"GET", "HEAD", "OPTIONS"} and request.headers.get(
                "origin"
            ) != origin.rstrip("/"):
                response = JSONResponse(
                    status_code=403, content={"error": {"message": "Untrusted request origin."}}
                )
            else:
                response = await call_next(request)
            status = response.status_code
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["X-Request-ID"] = correlation
            return response
        except Exception:
            logger.Exception("Unhandled API error")
            return JSONResponse(
                status_code=500,
                content={"error": {"message": "An unexpected error occurred."}},
                headers={"X-Request-ID": correlation},
            )
        finally:
            route = getattr(request.scope.get("route"), "path", "<unmatched>")
            requests.Info(
                "%s %s status=%s duration_ms=%.1f",
                request.method,
                route,
                status,
                (time.perf_counter() - started) * 1000,
            )
            request_id.reset(context)

    @app.exception_handler(HTTPException)
    async def http_error(request, exc):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"message": str(exc.detail)}},
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request, exc):
        return JSONResponse(
            status_code=422, content={"error": {"message": "Please check the submitted fields."}}
        )

    @app.exception_handler(MySQLError)
    async def database_error(request, exc):
        logger.Error("Database request failed (%s)", type(exc).__name__)
        return JSONResponse(
            status_code=503, content={"error": {"message": "Database unavailable. Try again soon."}}
        )

    app.include_router(router)
    app.include_router(admin_router)
    return app


app = create_app()
