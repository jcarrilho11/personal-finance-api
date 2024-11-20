from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import logging
import uuid

logger = logging.getLogger(__name__)


async def add_request_id_middleware(request: Request, call_next):
    """Add request ID to all responses."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id
    
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Handle HTTP exceptions with consistent format."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    
    # Maps status codes to error codes
    error_codes = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        429: "TOO_MANY_REQUESTS",
        500: "INTERNAL_ERROR"
    }
    
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "code": error_codes.get(exc.status_code, "ERROR"),
            "message": exc.detail,
            "request_id": request_id
        },
        headers={"X-Request-ID": request_id}
    )


async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors with consistent format."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    
    errors = []
    first_error_msg = "Validation failed"
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(x) for x in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })
        # Uss the first error message as the main message
        if len(errors) == 1:
            first_error_msg = error["msg"]
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "code": "VALIDATION_ERROR",
            "message": first_error_msg,
            "details": errors,
            "request_id": request_id
        },
        headers={
            "X-Request-ID": request_id
        }
    )
