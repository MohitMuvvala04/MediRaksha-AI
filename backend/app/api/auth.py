
import os
import re
import time
import logging
import secrets
import hashlib
import threading
from collections import defaultdict, deque

from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import User, PasswordResetToken

from app.services.email_service import (
    EmailServiceError,
    build_password_reset_link,
    resolve_email_provider,
    send_password_reset_email,
)
from app.services.security import (
    verify_password,
    create_access_token,
    get_current_user,
    hash_password
)


# ============================================================
# CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(dotenv_path=BACKEND_DIR / ".env", override=False)

RESET_TOKEN_EXPIRE_MINUTES = 20
DEFAULT_RESET_RATE_LIMIT_MAX_REQUESTS = 5
DEFAULT_RESET_RATE_LIMIT_WINDOW_SECONDS = 900

_rate_limit_lock = threading.Lock()
_reset_rate_buckets: dict[str, deque[float]] = defaultdict(deque)


def clear_reset_rate_limit() -> None:
    """Clear in-memory password-reset rate limit buckets."""
    with _rate_limit_lock:
        _reset_rate_buckets.clear()


def _get_reset_rate_limit_config() -> tuple[int, int]:
    try:
        max_req = int(
            os.getenv(
                "RESET_RATE_LIMIT_MAX_REQUESTS",
                str(DEFAULT_RESET_RATE_LIMIT_MAX_REQUESTS),
            )
        )
    except ValueError:
        max_req = DEFAULT_RESET_RATE_LIMIT_MAX_REQUESTS

    try:
        window_sec = int(
            os.getenv(
                "RESET_RATE_LIMIT_WINDOW_SECONDS",
                str(DEFAULT_RESET_RATE_LIMIT_WINDOW_SECONDS),
            )
        )
    except ValueError:
        window_sec = DEFAULT_RESET_RATE_LIMIT_WINDOW_SECONDS

    return max(1, max_req), max(1, window_sec)


def _extract_client_ip(http_request: Request | None) -> str:
    if http_request is None:
        return "unknown"
    forwarded_for = http_request.headers.get("X-Forwarded-For", "").strip()
    if forwarded_for:
        return forwarded_for.split(",")[0].strip() or "unknown"
    if http_request.client and http_request.client.host:
        return http_request.client.host
    return "unknown"


def _enforce_reset_rate_limit(client_ip: str, email: str) -> None:
    max_requests, window_seconds = _get_reset_rate_limit_config()
    now = time.monotonic()
    keys = (
        f"ip:{client_ip}",
        f"ip_email:{client_ip}:{email}",
    )

    with _rate_limit_lock:
        for key in keys:
            bucket = _reset_rate_buckets[key]
            while bucket and (now - bucket[0]) >= window_seconds:
                bucket.popleft()

            if len(bucket) >= max_requests:
                retry_after = max(1, int(window_seconds - (now - bucket[0])))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Too many password reset requests. Please try again later.",
                    headers={"Retry-After": str(retry_after)},
                )

        for key in keys:
            _reset_rate_buckets[key].append(now)

router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"]
)


# ============================================================
# REQUEST SCHEMAS
# ============================================================

class LoginRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):

        value = value.strip().lower()

        pattern = (
            r"^[A-Za-z0-9._%+-]+@"
            r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
        )

        if not re.fullmatch(pattern, value):
            raise ValueError("Please enter a valid email address.")

        return value


class ForgotPasswordRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=5, max_length=255)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value):

        value = value.strip().lower()

        pattern = (
            r"^[A-Za-z0-9._%+-]+@"
            r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
        )

        if not re.fullmatch(pattern, value):
            raise ValueError("Please enter a valid email address.")

        return value


class ResetPasswordRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=20, max_length=200)

    new_password: str = Field(
        min_length=12,
        max_length=128
    )

    confirm_password: str | None = Field(
        default=None,
        max_length=128
    )

    @field_validator("new_password")
    @classmethod
    def validate_password(cls, value):

        if not re.search(r"[A-Z]", value):
            raise ValueError(
                "Password must contain an uppercase letter."
            )

        if not re.search(r"[a-z]", value):
            raise ValueError(
                "Password must contain a lowercase letter."
            )

        if not re.search(r"\d", value):
            raise ValueError(
                "Password must contain a number."
            )

        if not re.search(r"[^A-Za-z0-9]", value):
            raise ValueError(
                "Password must contain a special character."
            )

        return value

    @model_validator(mode="after")
    def validate_confirmation_matches(self):

        if (
            self.confirm_password is not None
            and self.new_password != self.confirm_password
        ):
            raise ValueError(
                "Password confirmation does not match new password."
            )

        return self


# ============================================================
# TOKEN HELPERS
# ============================================================

def generate_reset_token():

    return secrets.token_urlsafe(32)


def hash_reset_token(token: str):

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


# ============================================================
# EMAIL SERVICE DELEGATE
# ============================================================

def send_reset_email(email: str, reset_link: str) -> bool:
    """Delegate password reset delivery to backend email_service."""
    return send_password_reset_email(
        email,
        reset_link,
        expire_minutes=RESET_TOKEN_EXPIRE_MINUTES,
    )


# ============================================================
# LOGIN API
# ============================================================

@router.post("/login")
def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):

    user = (
        db.query(User)
        .filter(User.email == request.email)
        .first()
    )

    if not user or not verify_password(
        request.password,
        user.password_hash
    ):

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    if not user.is_active:

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is inactive. Contact the administrator."
        )

    access_token = create_access_token(
        user_id=user.id
    )

    return {
        "success": True,
        "message": "Login successful.",
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in_minutes": 30,
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "facility_id": user.facility_id,
            "is_active": user.is_active
        }
    }


# ============================================================
# FORGOT PASSWORD API
# ============================================================

@router.post("/forgot-password")
def forgot_password(
    payload: ForgotPasswordRequest,
    http_request: Request,
    db: Session = Depends(get_db)
):
    client_ip = _extract_client_ip(http_request)
    _enforce_reset_rate_limit(client_ip, payload.email)

    try:
        provider = resolve_email_provider()
    except EmailServiceError as config_exc:
        raise HTTPException(
            status_code=config_exc.status_code,
            detail=config_exc.message,
        )

    email_dispatched = provider in ("resend", "smtp")
    generic_response = {
        "success": True,
        "email_dispatched": email_dispatched,
        "message": (
            "If an account exists with this email, "
            "password reset instructions have been sent."
            if email_dispatched
            else (
                "If an account exists with this email, a reset request was processed. "
                "Outbound email delivery is not enabled on this server yet."
            )
        )
    }

    user = (
        db.query(User)
        .filter(
            User.email == payload.email,
            User.is_active.is_(True)
        )
        .first()
    )

    if not user:
        return generic_response

    try:
        # Invalidate previous unused reset tokens.
        db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None)
        ).delete(synchronize_session=False)

        raw_token = generate_reset_token()
        token_hash = hash_reset_token(raw_token)

        expires_at = (
            datetime.now(timezone.utc)
            + timedelta(minutes=RESET_TOKEN_EXPIRE_MINUTES)
        )

        reset_record = PasswordResetToken(
            token_hash=token_hash,
            user_id=user.id,
            expires_at=expires_at,
            used_at=None
        )

        db.add(reset_record)
        db.commit()

        reset_link = build_password_reset_link(raw_token)

        try:
            send_reset_email(user.email, reset_link)
        except EmailServiceError as delivery_exc:
            # Remove the newly created token if outbound email delivery failed
            db.query(PasswordResetToken).filter(
                PasswordResetToken.token_hash == token_hash
            ).delete(synchronize_session=False)
            db.commit()
            raise HTTPException(
                status_code=delivery_exc.status_code,
                detail=delivery_exc.message,
            )
        except Exception as delivery_exc:
            db.query(PasswordResetToken).filter(
                PasswordResetToken.token_hash == token_hash
            ).delete(synchronize_session=False)
            db.commit()
            logger.error(
                "Password reset email delivery failed (%s).",
                type(delivery_exc).__name__
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to send password reset email right now. Please try again later."
            )

        return generic_response

    except HTTPException:
        raise

    except Exception as exc:
        db.rollback()
        logger.error(
            "Password reset request processing failed (%s).",
            type(exc).__name__
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process password reset request right now."
        )


# ============================================================
# RESET PASSWORD API
# ============================================================

@router.post("/reset-password")
def reset_password(
    request: ResetPasswordRequest,
    db: Session = Depends(get_db)
):

    token_hash = hash_reset_token(request.token)

    reset_record = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash == token_hash
        )
        .with_for_update()
        .first()
    )

    if not reset_record:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset link."
        )

    now = datetime.now(timezone.utc)

    expires_at = reset_record.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(
            tzinfo=timezone.utc
        )

    if (
        reset_record.used_at is not None
        or expires_at <= now
    ):

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset link."
        )

    user = (
        db.query(User)
        .filter(
            User.id == reset_record.user_id,
            User.is_active.is_(True)
        )
        .first()
    )

    if not user:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset link."
        )

    try:

        user.password_hash = hash_password(
            request.new_password
        )

        reset_record.used_at = now

        # Invalidate all other unused reset tokens.

        db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.token_hash != token_hash,
            PasswordResetToken.used_at.is_(None)
        ).delete(synchronize_session=False)

        db.commit()

        return {
            "success": True,
            "message": (
                "Password reset successfully. Please log in."
            )
        }

    except Exception as exc:

        db.rollback()

        logger.error(
            "Password reset operation failed (%s).",
            type(exc).__name__
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to reset password. Please try again."
        )


# ============================================================
# CURRENT USER PROFILE API
# ============================================================

@router.get("/me")
def get_my_profile(
    current_user: User = Depends(get_current_user)
):

    return {
        "success": True,
        "user": {
            "id": current_user.id,
            "email": current_user.email,
            "full_name": current_user.full_name,
            "role": current_user.role,
            "facility_id": current_user.facility_id,
            "is_active": current_user.is_active
        }
    }


# ============================================================
# LOGOUT API
# ============================================================

@router.post("/logout")
def logout(
    current_user: User = Depends(get_current_user)
):

    return {
        "success": True,
        "message": (
            "Logout successful. Please discard your access token."
        )
    }
