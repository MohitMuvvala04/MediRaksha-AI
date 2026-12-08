
import re
import logging
import secrets
import hashlib
from typing import Literal

from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.models import User, PasswordResetToken

from app.services.demo_accounts import (
    DEMO_ROLE_PROFILES,
    authenticate_demo_role,
    is_demo_access_enabled,
    is_demo_email,
    is_demo_user,
)
from app.services.email_service import (
    EmailServiceError,
    build_password_reset_link,
    resolve_email_provider,
    send_password_reset_email,
)
from app.services.rate_limit import (
    SlidingWindowRateLimiter,
    extract_client_ip,
    get_int_env,
)
from app.services.security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_SECRET_KEY,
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
DEFAULT_LOGIN_RATE_LIMIT_MAX_REQUESTS = 10
DEFAULT_LOGIN_RATE_LIMIT_WINDOW_SECONDS = 300
DEFAULT_DEMO_LOGIN_RATE_LIMIT_MAX_REQUESTS = 20
DEFAULT_DEMO_LOGIN_RATE_LIMIT_WINDOW_SECONDS = 300

_reset_rate_limiter = SlidingWindowRateLimiter()
_login_failure_limiter = SlidingWindowRateLimiter()
_demo_login_limiter = SlidingWindowRateLimiter()


def clear_reset_rate_limit() -> None:
    """Clear in-memory password-reset rate limit buckets."""
    _reset_rate_limiter.clear()


def clear_login_rate_limit() -> None:
    """Clear in-memory failed login rate limit buckets."""
    _login_failure_limiter.clear()


def clear_demo_login_rate_limit() -> None:
    """Clear in-memory demo login rate limit buckets."""
    _demo_login_limiter.clear()


def _enforce_demo_login_rate_limit(client_ip: str) -> None:
    max_requests = get_int_env(
        "DEMO_LOGIN_RATE_LIMIT_MAX_REQUESTS",
        DEFAULT_DEMO_LOGIN_RATE_LIMIT_MAX_REQUESTS,
    )
    window_seconds = get_int_env(
        "DEMO_LOGIN_RATE_LIMIT_WINDOW_SECONDS",
        DEFAULT_DEMO_LOGIN_RATE_LIMIT_WINDOW_SECONDS,
    )
    _demo_login_limiter.enforce(
        limits=((f"demo_ip:{client_ip}", max_requests),),
        window_seconds=window_seconds,
        detail="Too many demo login requests. Please try again later.",
    )


def _get_login_rate_limit_config() -> tuple[int, int]:
    return (
        get_int_env("LOGIN_RATE_LIMIT_MAX_REQUESTS", DEFAULT_LOGIN_RATE_LIMIT_MAX_REQUESTS),
        get_int_env("LOGIN_RATE_LIMIT_WINDOW_SECONDS", DEFAULT_LOGIN_RATE_LIMIT_WINDOW_SECONDS),
    )


def _check_login_rate_limit(client_ip: str, email: str) -> None:
    max_requests, window_seconds = _get_login_rate_limit_config()
    _login_failure_limiter.check_limits(
        limits=(
            (f"ip_email:{client_ip}:{email}", max_requests),
            (f"ip:{client_ip}", max_requests * 5),
        ),
        window_seconds=window_seconds,
        detail="Too many failed login attempts. Please try again later.",
    )


def _record_failed_login(client_ip: str, email: str) -> None:
    _, window_seconds = _get_login_rate_limit_config()
    _login_failure_limiter.record(
        keys=(f"ip_email:{client_ip}:{email}", f"ip:{client_ip}"),
        window_seconds=window_seconds,
    )


def _clear_login_failures_for_account(client_ip: str, email: str) -> None:
    _login_failure_limiter.clear_key(f"ip_email:{client_ip}:{email}")


def _extract_client_ip(http_request: Request | None) -> str:
    return extract_client_ip(http_request)


def _enforce_reset_rate_limit(client_ip: str, email: str) -> None:
    max_requests = get_int_env(
        "RESET_RATE_LIMIT_MAX_REQUESTS",
        DEFAULT_RESET_RATE_LIMIT_MAX_REQUESTS,
    )
    window_seconds = get_int_env(
        "RESET_RATE_LIMIT_WINDOW_SECONDS",
        DEFAULT_RESET_RATE_LIMIT_WINDOW_SECONDS,
    )
    _reset_rate_limiter.enforce(
        limits=(
            (f"ip:{client_ip}", max_requests),
            (f"ip_email:{client_ip}:{email}", max_requests),
        ),
        window_seconds=window_seconds,
        detail="Too many password reset requests. Please try again later.",
    )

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


class DemoLoginRequest(BaseModel):

    model_config = ConfigDict(extra="forbid")

    role: Literal[
        "DISTRICT_ADMIN",
        "DISTRICT_PHARMACIST",
        "FACILITY_PHARMACIST",
        "PROCUREMENT_OFFICER",
    ]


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


def _serialize_user(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "facility_id": user.facility_id,
        "is_active": user.is_active,
        "is_demo": is_demo_user(user),
    }


# ============================================================
# LOGIN API
# ============================================================

@router.post("/login")
def login(
    request: LoginRequest,
    http_request: Request,
    db: Session = Depends(get_db)
):
    client_ip = _extract_client_ip(http_request)
    _check_login_rate_limit(client_ip, request.email)

    user = (
        db.query(User)
        .filter(User.email == request.email)
        .first()
    )

    if not user or not verify_password(
        request.password,
        user.password_hash
    ):
        _record_failed_login(client_ip, request.email)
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

    _clear_login_failures_for_account(client_ip, request.email)

    demo_mode = is_demo_user(user)
    access_token = create_access_token(
        user_id=user.id,
        extra_claims={"demo": True} if demo_mode else None,
    )

    return {
        "success": True,
        "message": "Login successful.",
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in_minutes": ACCESS_TOKEN_EXPIRE_MINUTES,
        "demo_mode": demo_mode,
        "user": _serialize_user(user),
    }


# ============================================================
# RECRUITER DEMO LOGIN API
# ============================================================

@router.post("/demo-login")
def demo_login(
    payload: DemoLoginRequest,
    http_request: Request,
    db: Session = Depends(get_db),
):
    if not is_demo_access_enabled():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Recruiter demo access is currently disabled.",
        )

    client_ip = _extract_client_ip(http_request)
    _enforce_demo_login_rate_limit(client_ip)

    if payload.role not in DEMO_ROLE_PROFILES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported demo role.",
        )

    user = authenticate_demo_role(
        db,
        payload.role,
        jwt_secret_key=JWT_SECRET_KEY,
        hash_password_fn=hash_password,
        verify_password_fn=verify_password,
    )

    access_token = create_access_token(
        user_id=user.id,
        extra_claims={"demo": True},
    )

    return {
        "success": True,
        "message": "Demo login successful.",
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in_minutes": ACCESS_TOKEN_EXPIRE_MINUTES,
        "demo_mode": True,
        "user": _serialize_user(user),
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

    if is_demo_email(payload.email):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Password reset is disabled for demo accounts.",
        )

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

    if is_demo_user(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Password reset is disabled for demo accounts.",
        )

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

    if is_demo_user(user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Password reset is disabled for demo accounts.",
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
        "demo_mode": is_demo_user(current_user),
        "user": _serialize_user(current_user),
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
