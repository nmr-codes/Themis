import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("themis")


class AppError(Exception):
    """Domain error rendered as {"error": message, "code": code}."""

    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def bad_request(message: str, code: str = "bad_request") -> AppError:
    return AppError(400, code, message)


def unauthorized(message: str = "Autentifikatsiya talab qilinadi", code: str = "unauthorized") -> AppError:
    return AppError(401, code, message)


def forbidden(message: str = "Ruxsat etilmagan", code: str = "forbidden") -> AppError:
    return AppError(403, code, message)


def not_found(message: str = "Topilmadi", code: str = "not_found") -> AppError:
    return AppError(404, code, message)


def conflict(message: str, code: str = "conflict") -> AppError:
    return AppError(409, code, message)


def _json(status: int, code: str, message: str, **extra) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": message, "code": code, **extra})


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return _json(exc.status_code, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        details = [
            {"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]}
            for e in exc.errors()
        ]
        return _json(422, "validation_error", "So'rov ma'lumotlari noto'g'ri", details=details)

    @app.exception_handler(IntegrityError)
    async def _integrity(request: Request, exc: IntegrityError):
        # Races on unique constraints (double review, duplicate email) and FK violations land here.
        log.warning("Integrity error on %s %s: %s", request.method, request.url.path, exc.orig)
        return _json(409, "conflict", "Amal ma'lumotlar yaxlitligi qoidasiga zid keldi")

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException):
        return _json(exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return _json(500, "internal_error", "Server xatosi")
