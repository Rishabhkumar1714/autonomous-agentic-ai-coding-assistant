"""One consistent, structured error format for the whole API."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas import ErrorDetail, ErrorResponse

_STATUS_CODES = {404: "not_found", 405: "method_not_allowed"}


class AppError(Exception):
    """Raise this anywhere; the handler below turns it into a structured response."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def _response(status_code: int, detail: ErrorDetail) -> JSONResponse:
    body = ErrorResponse(error=detail).model_dump(exclude_none=True)
    return JSONResponse(status_code=status_code, content=body)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return _response(exc.status_code, ErrorDetail(code=exc.code, message=exc.message))

    @app.exception_handler(RequestValidationError)
    async def _validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Only location + message: never echo user-supplied input back.
        details = [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]
        return _response(
            422,
            ErrorDetail(
                code="validation_error", message="Request validation failed", details=details
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _STATUS_CODES.get(exc.status_code, "http_error")
        return _response(exc.status_code, ErrorDetail(code=code, message=str(exc.detail)))
