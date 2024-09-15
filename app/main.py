from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError
import logging
from app.config import settings
from app.database import engine, Base
from app.middleware import (
    add_request_id_middleware,
    http_exception_handler,
    validation_exception_handler
)
from app.routers import auth, accounts, transactions

# Configures logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Creates tables
Base.metadata.create_all(bind=engine)

# Creates FastAPI app
app = FastAPI(
    title="Personal Finance API",
    description="Comprehensive personal finance management API with secure authentication, account management, and transaction tracking. All protected routes require HTTP Bearer token authentication.",
    version="1.0.0",
    openapi_tags=[
        {"name": "auth", "description": "Authentication operations - Register, login, logout, and user management"},
        {"name": "accounts", "description": "Account management - Create and manage financial accounts"},
        {"name": "transactions", "description": "Transaction operations - Record and track financial transactions"}
    ],
    openapi_extra={
        "components": {
            "securitySchemes": {
                "auth": {
                    "type": "http",
                    "scheme": "bearer"
                }
            }
        }
    }
)

# Adds CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"]
)

# Adds custom middleware
@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    return await add_request_id_middleware(request, call_next)

# Registers exception handlers
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)

# Includes routers
app.include_router(auth.router)
app.include_router(accounts.router)
app.include_router(transactions.router)

# Health check
from datetime import datetime, timezone

@app.get("/health")
def health_check():
    """Health check endpoint."""
    return {
        "status": "ok",
        "version": "1.0.0",
        "time": datetime.now(timezone.utc).isoformat().replace('+00:00', 'Z')
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
