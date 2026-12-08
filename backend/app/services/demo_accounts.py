import hashlib
import hmac
import logging
import os
from dataclasses import dataclass
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.models import Facility, User

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DemoRoleProfile:
    role: str
    email_env_key: str
    password_env_key: str
    default_email: str
    full_name: str
    facility_id: str | None


DEMO_ROLE_PROFILES: dict[str, DemoRoleProfile] = {
    "DISTRICT_ADMIN": DemoRoleProfile(
        role="DISTRICT_ADMIN",
        email_env_key="RECRUITER_DEMO_ADMIN_EMAIL",
        password_env_key="RECRUITER_DEMO_ADMIN_PASSWORD",
        default_email="demo.admin@mediraksha.local",
        full_name="Demo District Administrator",
        facility_id=None,
    ),
    "DISTRICT_PHARMACIST": DemoRoleProfile(
        role="DISTRICT_PHARMACIST",
        email_env_key="RECRUITER_DEMO_PHARMACIST_EMAIL",
        password_env_key="RECRUITER_DEMO_PHARMACIST_PASSWORD",
        default_email="demo.pharmacist@mediraksha.local",
        full_name="Demo District Pharmacist",
        facility_id=None,
    ),
    "FACILITY_PHARMACIST": DemoRoleProfile(
        role="FACILITY_PHARMACIST",
        email_env_key="RECRUITER_DEMO_FACILITY_EMAIL",
        password_env_key="RECRUITER_DEMO_FACILITY_PASSWORD",
        default_email="demo.facility@mediraksha.local",
        full_name="Demo Facility Pharmacist",
        facility_id=os.getenv("RECRUITER_DEMO_FACILITY_ID", "FAC003").strip() or "FAC003",
    ),
    "PROCUREMENT_OFFICER": DemoRoleProfile(
        role="PROCUREMENT_OFFICER",
        email_env_key="RECRUITER_DEMO_PROCUREMENT_EMAIL",
        password_env_key="RECRUITER_DEMO_PROCUREMENT_PASSWORD",
        default_email="demo.procurement@mediraksha.local",
        full_name="Demo Procurement Officer",
        facility_id=None,
    ),
}


def is_demo_access_enabled() -> bool:
    raw = os.getenv("DEMO_ACCESS_ENABLED", "true").strip().lower()
    return raw in ("1", "true", "yes", "on")


def get_demo_email_for_role(role: str) -> str:
    profile = DEMO_ROLE_PROFILES[role]
    return os.getenv(profile.email_env_key, profile.default_email).strip().lower()


def get_all_demo_emails() -> set[str]:
    return {get_demo_email_for_role(role) for role in DEMO_ROLE_PROFILES}


def is_demo_email(email: str | None) -> bool:
    if not email:
        return False
    return email.strip().lower() in get_all_demo_emails()


def is_demo_user(user: User | None) -> bool:
    if user is None:
        return False
    if bool(getattr(user, "_is_demo_session", False)):
        return True
    return is_demo_email(getattr(user, "email", None))


def resolve_demo_credential(role: str, jwt_secret_key: str) -> tuple[str, bool]:
    """
    Resolve the server-side authentication credential for a dedicated demo account.
    Returns (secret, is_explicit_env_override).
    """
    profile = DEMO_ROLE_PROFILES[role]
    configured = os.getenv(profile.password_env_key, "").strip()
    if configured:
        return configured, True

    # Derive a deterministic, high-entropy server-only secret from JWT_SECRET_KEY
    # so no hardcoded password is stored in source code or frontend bundles.
    derived = hmac.new(
        jwt_secret_key.encode("utf-8"),
        f"mediraksha-recruiter-demo:{role}".encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"Demo#{derived[:36]}!", False


def authenticate_demo_role(
    db: Session,
    role: str,
    *,
    jwt_secret_key: str,
    hash_password_fn,
    verify_password_fn,
) -> User:
    """
    Provision (if missing) and authenticate the dedicated demo User record
    for the requested role through the standard Argon2 password pipeline.
    """
    if role not in DEMO_ROLE_PROFILES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported demo role.",
        )

    profile = DEMO_ROLE_PROFILES[role]
    demo_email = get_demo_email_for_role(role)
    facility_id = (
        (os.getenv("RECRUITER_DEMO_FACILITY_ID", profile.facility_id or "FAC003").strip() or "FAC003")
        if role == "FACILITY_PHARMACIST"
        else profile.facility_id
    )
    server_secret, is_explicit = resolve_demo_credential(role, jwt_secret_key)

    user = db.query(User).filter(User.email == demo_email).first()

    if user is None:
        if facility_id:
            facility = (
                db.query(Facility)
                .filter(Facility.id == facility_id)
                .first()
            )
            if not facility:
                logger.error(
                    "Cannot provision demo account for %s: assigned facility %s not found.",
                    role,
                    facility_id,
                )
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Demo facility configuration is currently unavailable.",
                )

        new_user = User(
            id=str(uuid4()),
            email=demo_email,
            full_name=profile.full_name,
            password_hash=hash_password_fn(server_secret),
            role=profile.role,
            facility_id=facility_id,
            is_active=True,
        )
        try:
            db.add(new_user)
            db.commit()
            db.refresh(new_user)
            user = new_user
        except IntegrityError:
            db.rollback()
            user = db.query(User).filter(User.email == demo_email).first()
            if user is None:
                logger.exception(
                    "Concurrent demo account provisioning failed for %s.",
                    role,
                )
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Demo account provisioning is temporarily unavailable.",
                )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This demo account is currently disabled.",
        )

    if user.role != profile.role:
        logger.error("Demo account role mismatch for %s.", role)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo account role configuration mismatch.",
        )

    if not verify_password_fn(server_secret, user.password_hash):
        if is_explicit:
            logger.error("Configured demo password verification failed for %s.", role)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Demo account authentication failed.",
            )

        # If JWT_SECRET_KEY was rotated on the server for an auto-managed demo row,
        # re-sync its hash with the current derived server secret and re-verify.
        user.password_hash = hash_password_fn(server_secret)
        db.commit()
        db.refresh(user)

        if not verify_password_fn(server_secret, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Demo account authentication failed.",
            )

    user._is_demo_session = True
    return user
