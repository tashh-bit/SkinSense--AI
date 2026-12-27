"""
SkinSense AI - Clinical REST API (FastAPI v2)
Features:
- FastAPI lifespan management (loads neural model once, primes warmup)
- Structured JSON request logging & X-Request-ID correlation tracking
- In-memory rate limiting protection
- Global exception handling with friendly diagnostics
- Threadpool asynchronous execution
- Backward compatible /api/analyze and /api/health routes
"""
import time
import uuid
import json
import logging
from contextlib import asynccontextmanager
from typing import Dict, Any

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.config import settings
from app.services.inference_service import inference_service
from app.routers import analyze_router, health_router, auth_router

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='{"time": "%(asctime)s", "level": "%(levelname)s", "message": "%(message)s"}'
)
logger = logging.getLogger("skinsense.api")


# Rate Limiter (sliding window per IP)
client_request_history: Dict[str, list] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application Lifespan Event Handler:
    Loads neural model ONCE into memory at boot and executes warm-up inference pass.
    """
    logger.info("Starting SkinSense AI Clinical Backend v2.0...")
    try:
        inference_service.load_model()
        logger.info(f"Model '{inference_service.architecture}' successfully loaded and primed with warmup inference.")
    except Exception as e:
        logger.error(f"Error loading model during lifespan startup: {e}")

    yield

    logger.info("Shutting down SkinSense AI Backend...")
    inference_service.executor.shutdown(wait=False)


app = FastAPI(
    title="SkinSense AI - Dermatology Clinical Backend",
    description="Advanced AI-assisted dermal condition screening, quality gating, and skincare guidance API.",
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# 1. CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_origin_regex=r"^https:\/\/.*\.vercel\.app$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "X-Response-Time-MS"]
)


# 2. Request Correlation & Structured Logging Middleware
@app.middleware("http")
async def logging_and_request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    start_time = time.perf_counter()

    # Rate Limiting
    client_ip = request.client.host if request.client else "unknown"
    now = time.time()
    reqs = client_request_history.get(client_ip, [])
    # Filter within last 60 seconds
    valid_reqs = [t for t in reqs if now - t < settings.RATE_LIMIT_WINDOW_SECONDS]
    if len(valid_reqs) >= settings.RATE_LIMIT_REQUESTS:
        return JSONResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content={"detail": "Too many requests. Please wait a moment before analyzing more images."},
            headers={"X-Request-ID": request_id}
        )
    valid_reqs.append(now)
    client_request_history[client_ip] = valid_reqs

    response = await call_next(request)

    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Response-Time-MS"] = str(elapsed_ms)

    logger.info(
        json.dumps({
            "request_id": request_id,
            "ip": client_ip,
            "method": request.method,
            "path": request.url.path,
            "status": response.status_code,
            "duration_ms": elapsed_ms
        })
    )
    return response


# 3. Global Exception Handlers
@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "code": exc.status_code,
            "message": exc.detail,
            "detail": exc.detail,
            "path": request.url.path
        }
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = [f"{err['loc'][-1]}: {err['msg']}" for err in exc.errors()]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "status": "validation_error",
            "message": "Invalid request parameters.",
            "details": errors
        }
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.url.path}: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "status": "server_error",
            "message": "An internal error occurred during dermal image processing. Please retry."
        }
    )


# 4. Mount Routers
app.include_router(analyze_router)
app.include_router(health_router)
app.include_router(auth_router)


@app.get("/")
def read_root():
    return {
        "system": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status": "online",
        "docs": "/docs",
        "health": "/api/health",
        "model_info": "/api/model-info"
    }
