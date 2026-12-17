"""FastAPI application entrypoint.

- Registers CORS middleware
- Mounts all module routers under /api/v1/
- Registers global error handlers
- Provides a health check endpoint
- Automatically seeds database with realistic demo data on startup if empty
"""

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cache import cache
from app.core.config import settings
from app.core.db import async_session_factory, engine, get_db
from app.core.errors import AppError
from app.core.observability import setup_observability
from app.core.response import app_error_handler, unhandled_error_handler
from app.modules.admin.router import router as admin_router
from app.modules.availability.router import router as availability_router
from app.modules.booking_lifecycle.router import router as booking_lifecycle_router
from app.modules.bookings.router import router as bookings_router
from app.modules.categories.router import router as categories_router
from app.modules.contact.router import router as contact_router
from app.modules.disputes.router import router as disputes_router
from app.modules.earnings.router import router as earnings_router
from app.modules.favorites.router import router as favorites_router
from app.modules.geocoding.router import router as geocoding_router
from app.modules.notifications.router import router as notifications_router
from app.modules.payments.router import router as payments_router
from app.modules.portfolio.router import router as portfolio_router
from app.modules.professionals.models import Professional
from app.modules.professionals.router import router as professionals_router
from app.modules.push.router import router as push_router
from app.modules.review_response.router import router as review_response_router
from app.modules.reviews.router import router as reviews_router
from app.modules.service_area.router import router as service_area_router
from app.modules.settings.router import router as settings_router
from app.modules.users.router import router as users_router
from app.modules.verification.router import router as verification_router
from app.seed import seed_database

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Auto-seed database if empty on startup
    try:
        async with async_session_factory() as db:
            result = await db.execute(select(func.count(Professional.id)))
            count = result.scalar() or 0
            if count == 0:
                logger.info("Database has 0 professionals — auto-seeding realistic demo data...")
                await seed_database(db)
                logger.info("Database auto-seeded successfully!")
            else:
                logger.info("Database already contains %d professionals.", count)
    except Exception as exc:
        logger.warning("Auto-seed check encountered an issue on startup: %s", exc)
    yield
    await cache.close()


app = FastAPI(
    title="ProMarket API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# ── CORS ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Error handlers ──
app.add_exception_handler(AppError, app_error_handler)  # type: ignore[arg-type]
app.add_exception_handler(Exception, unhandled_error_handler)  # type: ignore[arg-type]

# ── Observability (OpenTelemetry + Prometheus /metrics + JSON logs) ──
setup_observability(app, engine)

# ── Routers ──
API_V1 = "/api/v1"
app.include_router(users_router, prefix=API_V1)
app.include_router(professionals_router, prefix=API_V1)
app.include_router(bookings_router, prefix=API_V1)
app.include_router(payments_router, prefix=API_V1)
app.include_router(reviews_router, prefix=API_V1)
app.include_router(notifications_router, prefix=API_V1)
app.include_router(contact_router, prefix=API_V1)
app.include_router(settings_router, prefix=API_V1)
app.include_router(categories_router, prefix=API_V1)
app.include_router(favorites_router, prefix=API_V1)
app.include_router(geocoding_router, prefix=API_V1)
app.include_router(availability_router, prefix=API_V1)
app.include_router(booking_lifecycle_router, prefix=API_V1)
app.include_router(push_router, prefix=API_V1)
app.include_router(review_response_router, prefix=API_V1)
app.include_router(disputes_router, prefix=API_V1)
app.include_router(verification_router, prefix=API_V1)
app.include_router(earnings_router, prefix=API_V1)
app.include_router(service_area_router, prefix=API_V1)
app.include_router(portfolio_router, prefix=API_V1)
app.include_router(admin_router, prefix=API_V1)


# ── Instance Identity Middleware ──
@app.middleware("http")
async def add_instance_identity_header(request: Request, call_next):
    """Attach X-Instance-Id to every response so NGINX load balancing is observable."""
    response = await call_next(request)
    response.headers["X-Instance-Id"] = settings.instance_id
    return response


# ── System Endpoints ──
@app.get("/api/v1/health", tags=["system"])
async def health_check():
    return {"status": "ok", "instance": settings.instance_id}


@app.get("/api/v1/health/ready", tags=["system"])
async def readiness_check(db: AsyncSession = Depends(get_db)):
    """Readiness probe for NGINX and rolling-deploy scripts.

    Verifies PostgreSQL connectivity (`SELECT 1`) and reports Redis status.
    Returns 503 if the primary database is unreachable.
    """
    try:
        await db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "instance": settings.instance_id, "database": "error"},
        )
    redis_status = await cache.ping()
    return {
        "status": "ready",
        "instance": settings.instance_id,
        "database": db_status,
        "redis": redis_status,
    }


@app.get("/api/v1/system/seed", tags=["system"])
@app.post("/api/v1/system/seed", tags=["system"])
async def trigger_seed(db: AsyncSession = Depends(get_db)):
    """Trigger database seeding of 7 realistic professional profiles and categories."""
    count = await seed_database(db)
    return {
        "success": True,
        "message": f"Successfully seeded {count} professional profiles and categories!",
        "count": count,
    }
