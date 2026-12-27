from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException


class ApiError(BaseModel):
    code: str
    message: str
    retryable: bool
    traceId: str


MESSAGES = {
    401: ("authentication_required", "Provide valid service credentials."),
    404: ("not_found", "Check the requested address."),
    405: ("method_not_allowed", "Use a supported request method."),
    422: ("invalid_request", "Check the required fields and their formats."),
    500: ("internal_error", "Something went wrong. Share the request ID with support."),
    503: ("not_ready", "The service is not ready. Try again shortly."),
    504: ("timeout", "The request timed out. Check the service before retrying."),
}


def error_response(request: Request, status: int) -> JSONResponse:
    code, message = MESSAGES.get(status, ("request_failed", "Check the request."))
    retryable = status in {503, 504} and request.method in {"GET", "HEAD"}
    if status in {503, 504} and not retryable:
        message = "The outcome is uncertain. Check whether the change was saved before continuing."
    error = ApiError(
        code=code,
        message=message,
        retryable=retryable,
        traceId=request.state.request_id,
    )
    request.state.error_code = code
    return JSONResponse(error.model_dump(), status_code=status)


async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    response = error_response(request, exc.status_code)
    if exc.headers:
        for name, value in exc.headers.items():
            if name.lower() in {"allow", "retry-after", "www-authenticate"}:
                response.headers[name] = value
    return response


async def validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    # Validation details can contain the original body or query values.
    return error_response(request, 422)
