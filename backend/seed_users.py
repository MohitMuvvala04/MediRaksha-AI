
import os
import logging
from uuid import uuid4
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.models import User, Facility
from app.services.security import hash_password


# ============================================================
# CONFIGURATION
# ============================================================

logger = logging.getLogger(__name__)

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")


# ============================================================
# DEMO USERS
# ============================================================

DEMO_USERS = [
    {
        "email_key": "DEMO_ADMIN_EMAIL",
        "password_key": "DEMO_ADMIN_PASSWORD",
        "default_email": "admin@mediraksha.local",
        "full_name": "District Administrator",
        "role": "DISTRICT_ADMIN",
        "facility_id": None
    },
    {
        "email_key": "DEMO_PHARMACIST_EMAIL",
        "password_key": "DEMO_PHARMACIST_PASSWORD",
        "default_email": "pharmacist@mediraksha.local",
        "full_name": "District Pharmacist",
        "role": "DISTRICT_PHARMACIST",
        "facility_id": None
    },
    {
        "email_key": "DEMO_FACILITY_EMAIL",
        "password_key": "DEMO_FACILITY_PASSWORD",
        "default_email": "facility@mediraksha.local",
        "full_name": "Facility Pharmacist",
        "role": "FACILITY_PHARMACIST",
        "facility_id": "FAC003"
    },
    {
        "email_key": "DEMO_PROCUREMENT_EMAIL",
        "password_key": "DEMO_PROCUREMENT_PASSWORD",
        "default_email": "procurement@mediraksha.local",
        "full_name": "Procurement Officer",
        "role": "PROCUREMENT_OFFICER",
        "facility_id": None
    }
]


# ============================================================
# CREATE USERS
# ============================================================

def seed_users():

    db: Session = SessionLocal()

    try:
        created_count = 0
        skipped_count = 0

        print("\nMediRaksha AI - Demo Account Setup")
        print("-----------------------------------")

        for account in DEMO_USERS:

            email = os.getenv(
                account["email_key"],
                account["default_email"]
            ).strip().lower()

            password = os.getenv(account["password_key"])

            if not password or len(password) < 12:
                raise ValueError(
                    f"Set a strong password of at least "
                    f"12 characters for {account['role']} "
                    f"in backend/.env."
                )

            if account["facility_id"]:
                facility = (
                    db.query(Facility)
                    .filter(
                        Facility.id == account["facility_id"]
                    )
                    .first()
                )

                if not facility:
                    raise ValueError(
                        f"Assigned facility "
                        f"{account['facility_id']} does not exist."
                    )

            existing_user = (
                db.query(User)
                .filter(User.email == email)
                .first()
            )

            if existing_user:
                print(
                    f"Already exists: {email} "
                    f"({existing_user.role})"
                )
                skipped_count += 1
                continue

            user = User(
                id=str(uuid4()),
                email=email,
                full_name=account["full_name"],
                password_hash=hash_password(password),
                role=account["role"],
                facility_id=account["facility_id"],
                is_active=True
            )

            db.add(user)
            created_count += 1

        db.commit()

        print("\nAccount setup completed successfully.")
        print(f"Created accounts: {created_count}")
        print(f"Existing accounts skipped: {skipped_count}")

        print("\nConfigured roles:")

        for account in DEMO_USERS:
            print(
                f"- {account['role']}: "
                f"{os.getenv(account['email_key'], account['default_email'])}"
            )

        print("\nPasswords are stored as Argon2 hashes.")

    except Exception:
        db.rollback()
        logger.exception("Demo account creation failed.")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    seed_users()
