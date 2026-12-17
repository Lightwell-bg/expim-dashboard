"""FastAPI application factory: API, uniform errors and optional static frontend."""
from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import api, config, db, services
from .fifo import InsufficientStock
from .schemas import ApiValidationError

logger = logging.getLogger(__name__)

DIST_DIR = config.PROJECT_ROOT / "frontend" / "dist"

_NO_FRONTEND_HTML = (
    "<!doctype html><html lang='ru'><meta charset='utf-8'><title>Дашборд</title>"
    "<body style='font-family:sans-serif;max-width:40rem;margin:3rem auto'>"
    "<h2>Интерфейс ещё не собран</h2>"
    "<p>Откройте папку <code>frontend</code> и выполните <code>npm run build</code>, "
    "затем обновите страницу. API доступно по адресу <code>/api/health</code>.</p></body></html>"
)


def _error(status: int, code: str, message: str, **extra: object) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, **extra}})


def _validation(fields: dict[str, str], message: str = "Проверьте введённые данные") -> JSONResponse:
    return _error(422, "validation_error", message, fields=fields)


def _field_name(loc: tuple) -> str:
    parts = [str(p) for p in loc if p not in ("body", "query", "path")]
    return ".".join(parts) or "body"


def _register_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def _on_request_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields: dict[str, str] = {}
        for err in exc.errors():
            name = _field_name(tuple(err.get("loc", ())))
            kind = err.get("type", "")
            if kind == "missing":
                msg = "Поле обязательно для заполнения"
            elif kind == "value_error":
                msg = str(err.get("msg", "")).removeprefix("Value error, ")
            elif kind in ("json_invalid", "model_attributes_type", "model_type"):
                msg = "Некорректное тело запроса"
            else:
                msg = "Некорректное значение"
            fields.setdefault(name, msg)
        return _validation(fields)

    @app.exception_handler(ApiValidationError)
    async def _on_api_validation(_: Request, exc: ApiValidationError) -> JSONResponse:
        return _validation(exc.fields, exc.message)

    @app.exception_handler(services.NotFound)
    async def _on_not_found(_: Request, exc: services.NotFound) -> JSONResponse:
        field = "product_id" if str(exc).startswith("Товар") else "marketplace_id"
        return _validation({field: str(exc)}, str(exc))

    @app.exception_handler(InsufficientStock)
    async def _on_insufficient(_: Request, exc: InsufficientStock) -> JSONResponse:
        return _error(
            409, "insufficient_stock", exc.message,
            product=exc.product_name, date=exc.sale_date, deficit=exc.deficit,
            requested=exc.requested, available=exc.available,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _on_http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        if exc.status_code == 404:
            return _error(404, "not_found", "Ресурс не найден")
        if exc.status_code == 405:
            return _error(405, "method_not_allowed", "Метод не поддерживается")
        return _error(exc.status_code, "http_error", str(exc.detail))


def _mount_frontend(app: FastAPI) -> None:
    dist = DIST_DIR
    has_dist = (dist / "index.html").is_file()
    if has_dist and (dist / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            return _error(404, "not_found", "Ресурс не найден")
        if not has_dist:
            return HTMLResponse(_NO_FRONTEND_HTML)
        candidate = (dist / full_path).resolve()
        if full_path and candidate.is_file() and Path(dist.resolve()) in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(dist / "index.html")


def create_app(db_path: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        path = db_path if db_path is not None else config.load_settings().db_path
        db.init_db(path)
        app.state.db_path = path
        yield

    app = FastAPI(title="Дашборд управленческой аналитики", lifespan=lifespan)
    _register_handlers(app)
    app.include_router(api.router)
    _mount_frontend(app)
    return app


app = create_app()
