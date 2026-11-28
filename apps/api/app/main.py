import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.database import engine
from app.core.errors import APIError, api_error_handler, global_exception_handler
from app.core.logging import LoggingMiddleware, logger
from app.core.paths import resolve_path
from app.core.rate_limit import setup_rate_limiting
from app.core.redis import close_redis, init_redis
from app.ml.predict import PneumoniaPredictor

settings = get_settings()
storage_dir = resolve_path(settings.storage_path)
os.makedirs(storage_dir, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    logger.info(f"MedVision API starting in '{settings.environment}' mode...")

    # Initialize Redis connection
    await init_redis()

    logger.info("Loading ML model into memory...")
    models_dir = os.path.dirname(resolve_path(settings.model_path))
    app.state.predictor = PneumoniaPredictor(models_dir=models_dir)
    yield
    # Shutdown
    logger.info("MedVision API shutting down...")
    await close_redis()
    await engine.dispose()


app = FastAPI(
    title="MedVision API",
    description="Educational Pneumonia Detection API — NOT for clinical use.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_exception_handler(APIError, api_error_handler)
app.add_exception_handler(Exception, global_exception_handler)
setup_rate_limiting(app)

app.add_middleware(GZipMiddleware, minimum_size=1000)

# CORS Middleware. The API uses no cookies, so credentials stay disabled (required for a "*" origin)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
    max_age=86400,
)

app.add_middleware(LoggingMiddleware)

# Mount Static Files dynamically from settings
app.mount("/storage/uploads", StaticFiles(directory=storage_dir), name="uploads")

# Register API routes
app.include_router(api_router, prefix="/api/v1")
