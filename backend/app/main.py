import os

from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db


# ============================================================
# API ROUTERS
# ============================================================

from app.api.dashboard import router as dashboard_router
from app.api.master_data import router as master_data_router
from app.api.stockouts import router as stockouts_router
from app.api.expiry import router as expiry_router
from app.api.redistribution import router as redistribution_router
from app.api.approvals import router as approvals_router
from app.api.procurement import router as procurement_router
from app.api.forecasting import router as forecasting_router
from app.api.inventory import router as inventory_router
from app.api.ai import router as ai_router
from app.api.chatbot import router as chatbot_router
from app.api.notifications import router as notifications_router
from app.api.auth import router as auth_router
from app.api.media import router as media_router


# ============================================================
# MEDIRAKSHA AI - MAIN APPLICATION
# ============================================================

app = FastAPI(
    title="MediRaksha AI",
    description=(
        "AI-powered Healthcare Medicine Supply Chain "
        "Intelligence Platform for Vijayawada - NTR District"
    ),
    version="1.0.0"
)


# ============================================================
# HTTP SECURITY HEADERS & CORS CONFIGURATION
# ============================================================

@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault(
        "Referrer-Policy",
        "strict-origin-when-cross-origin",
    )
    response.headers.setdefault(
        "Permissions-Policy",
        "geolocation=(), microphone=(), camera=()",
    )
    if request.url.path.startswith("/api/auth"):
        response.headers["Cache-Control"] = "no-store"

    forwarded_proto = request.headers.get("x-forwarded-proto", "").lower()
    if request.url.scheme == "https" or forwarded_proto == "https":
        response.headers.setdefault(
            "Strict-Transport-Security",
            "max-age=31536000; includeSubDomains",
        )
    return response


default_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://frontend-kohl-five-18.vercel.app",
]

env_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv("ALLOWED_ORIGINS", "").split(",")
    if origin.strip() and origin.strip() != "*"
]

allowed_origins = list(dict.fromkeys([*default_origins, *env_origins]))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS"
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
        "Origin",
        "X-Requested-With"
    ],
)


# ============================================================
# REGISTER API ROUTERS
# ============================================================

app.include_router(dashboard_router)
app.include_router(master_data_router)
app.include_router(stockouts_router)
app.include_router(expiry_router)
app.include_router(redistribution_router)
app.include_router(approvals_router)
app.include_router(procurement_router)
app.include_router(forecasting_router)
app.include_router(inventory_router)
app.include_router(ai_router)
app.include_router(chatbot_router)
app.include_router(notifications_router)
app.include_router(auth_router)
app.include_router(media_router)


# ============================================================
# ROOT ENDPOINT
# ============================================================

@app.get("/", tags=["System"])
def root():
    return {
        "success": True,
        "application": "MediRaksha AI",
        "message": "Welcome to MediRaksha AI",
        "description": (
            "Healthcare Medicine Supply Chain Intelligence Platform"
        ),
        "region": "Vijayawada - NTR District",
        "status": "running",
        "version": "1.0.0",
        "data_source": "PostgreSQL",
        "simulation_mode": True
    }


# ============================================================
# DATABASE HEALTH CHECK
# ============================================================

@app.get("/api/health", tags=["System"])
def health_check(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))

        return {
            "success": True,
            "status": "healthy",
            "application": "MediRaksha AI",
            "database": "connected"
        }

    except Exception:
        raise HTTPException(
            status_code=503,
            detail={
                "success": False,
                "status": "unhealthy",
                "application": "MediRaksha AI",
                "database": "disconnected"
            }
        )