import logging
import os
import smtplib
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import MagicMock, patch

import requests
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api import auth as auth_api
from app.database import get_db
from app.main import app
from app.models.models import PasswordResetToken, User
from app.services.security import hash_password, verify_password

TEST_OLD_PASSWORD = "OldStrong#Password1"
TEST_NEW_PASSWORD = "NewStrong#Password2"
REGISTERED_EMAIL = "pharmacist@mediraksha.local"
UNREGISTERED_EMAIL = "nobody@mediraksha.local"


def _mock_resend_http(status_code: int = 200, payload: dict | None = None):
    resp = MagicMock()
    resp.status_code = status_code
    if payload is not None:
        resp.json.return_value = payload
    else:
        resp.json.side_effect = ValueError("Invalid JSON")
    return resp


class TestPasswordResetFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.SessionLocal = sessionmaker(
            autocommit=False,
            autoflush=False,
            bind=cls.engine,
        )
        User.__table__.create(bind=cls.engine)
        PasswordResetToken.__table__.create(bind=cls.engine)

    @classmethod
    def tearDownClass(cls):
        PasswordResetToken.__table__.drop(bind=cls.engine)
        User.__table__.drop(bind=cls.engine)
        cls.engine.dispose()

    def setUp(self):
        auth_api.clear_reset_rate_limit()
        db = self.SessionLocal()
        db.query(PasswordResetToken).delete()
        db.query(User).delete()
        db.add(
            User(
                id="user-reset-1",
                email=REGISTERED_EMAIL,
                full_name="Test Pharmacist",
                password_hash=hash_password(TEST_OLD_PASSWORD),
                role="DISTRICT_PHARMACIST",
                facility_id=None,
                is_active=True,
            )
        )
        db.commit()
        db.close()

        def override_get_db():
            session = self.SessionLocal()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        app.dependency_overrides.clear()
        auth_api.clear_reset_rate_limit()

    def _get_latest_token_record(self):
        db = self.SessionLocal()
        try:
            return (
                db.query(PasswordResetToken)
                .filter(PasswordResetToken.user_id == "user-reset-1")
                .order_by(PasswordResetToken.expires_at.desc())
                .first()
            )
        finally:
            db.close()

    @patch.dict(
        os.environ,
        {
            "RESEND_API_KEY": "re_test_dummy_api_key_12345",
            "EMAIL_FROM": "onboarding@resend.dev",
            "FRONTEND_URL": "http://localhost:5173",
            "RESET_EMAIL_MODE": "console",
        },
        clear=False,
    )
    @patch("app.services.email_service.requests.post")
    def test_resend_delivery_html_email_generic_response_and_hash_storage(
        self, mock_post
    ):
        mock_post.return_value = _mock_resend_http(200, {"id": "email_12345"})

        with self.assertNoLogs("app.api.auth", level=logging.INFO):
            with self.assertNoLogs("app.services.email_service", level=logging.INFO):
                reg_resp = self.client.post(
                    "/api/auth/forgot-password",
                    json={"email": REGISTERED_EMAIL},
                )
                unreg_resp = self.client.post(
                    "/api/auth/forgot-password",
                    json={"email": UNREGISTERED_EMAIL},
                )

        self.assertEqual(reg_resp.status_code, 200)
        self.assertEqual(unreg_resp.status_code, 200)
        self.assertEqual(reg_resp.json(), unreg_resp.json())
        self.assertTrue(reg_resp.json()["email_dispatched"])
        self.assertEqual(mock_post.call_count, 1)

        post_url, call_kwargs = mock_post.call_args[0][0], mock_post.call_args[1]
        self.assertEqual(post_url, "https://api.resend.com/emails")
        self.assertEqual(
            call_kwargs["headers"]["Authorization"],
            "Bearer re_test_dummy_api_key_12345",
        )
        sent_payload = call_kwargs["json"]
        self.assertEqual(sent_payload["from"], "onboarding@resend.dev")
        self.assertEqual(sent_payload["to"], [REGISTERED_EMAIL])
        self.assertIn("20 minutes", sent_payload["html"])
        self.assertIn("http://localhost:5173/reset-password?token=", sent_payload["html"])
        self.assertIn("http://localhost:5173/reset-password?token=", sent_payload["text"])

        raw_token = (
            sent_payload["text"].split("token=", 1)[1].split()[0].strip()
        )
        record = self._get_latest_token_record()
        self.assertIsNotNone(record)
        self.assertNotEqual(record.token_hash, raw_token)
        self.assertEqual(record.token_hash, auth_api.hash_reset_token(raw_token))

        now = datetime.now(timezone.utc)
        expires_at = record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        delta_seconds = (expires_at - now).total_seconds()
        self.assertGreater(delta_seconds, 19 * 60)
        self.assertLessEqual(delta_seconds, 20 * 60 + 5)

    @patch.dict(
        os.environ,
        {
            "RESEND_API_KEY": "re_test_dummy_api_key_12345",
            "EMAIL_FROM": "onboarding@resend.dev",
            "FRONTEND_URL": "http://localhost:5173",
        },
        clear=False,
    )
    @patch("app.services.email_service.requests.post")
    def test_resend_http_error_and_timeout_do_not_claim_success_and_clean_up_token(
        self, mock_post
    ):
        mock_post.return_value = _mock_resend_http(
            422, {"message": "Invalid sender"}
        )
        with self.assertLogs("app.services.email_service", level=logging.ERROR) as logs:
            resp = self.client.post(
                "/api/auth/forgot-password",
                json={"email": REGISTERED_EMAIL},
            )
        self.assertEqual(resp.status_code, 503)
        self.assertIsNone(self._get_latest_token_record())
        joined = "\n".join(logs.output)
        self.assertNotIn("re_test_dummy_api_key_12345", joined)
        self.assertNotIn(REGISTERED_EMAIL, joined)

        mock_post.side_effect = requests.Timeout("timed out")
        resp_timeout = self.client.post(
            "/api/auth/forgot-password",
            json={"email": REGISTERED_EMAIL},
        )
        self.assertEqual(resp_timeout.status_code, 503)
        self.assertIsNone(self._get_latest_token_record())

    @patch.dict(
        os.environ,
        {
            "RESEND_API_KEY": "re_test_dummy_api_key_12345",
            "EMAIL_FROM": "",
            "SMTP_FROM_EMAIL": "",
            "FRONTEND_URL": "http://localhost:5173",
        },
        clear=False,
    )
    def test_invalid_email_configuration_returns_503_before_user_lookup(self):
        resp_reg = self.client.post(
            "/api/auth/forgot-password",
            json={"email": REGISTERED_EMAIL},
        )
        resp_unreg = self.client.post(
            "/api/auth/forgot-password",
            json={"email": UNREGISTERED_EMAIL},
        )
        self.assertEqual(resp_reg.status_code, 503)
        self.assertEqual(resp_unreg.status_code, 503)
        self.assertEqual(resp_reg.json(), resp_unreg.json())

    @patch.dict(
        os.environ,
        {
            "RESET_EMAIL_MODE": "resend",
            "RESEND_API_KEY": "",
            "EMAIL_FROM": "onboarding@resend.dev",
        },
        clear=False,
    )
    def test_missing_resend_api_key_returns_503(self):
        resp = self.client.post(
            "/api/auth/forgot-password",
            json={"email": REGISTERED_EMAIL},
        )
        self.assertEqual(resp.status_code, 503)

    @patch.dict(
        os.environ,
        {
            "RESEND_API_KEY": "",
            "RESET_EMAIL_MODE": "console",
        },
        clear=False,
    )
    def test_console_mode_does_not_log_token_and_reports_email_not_dispatched(self):
        with self.assertLogs("app.services.email_service", level=logging.INFO) as captured:
            resp = self.client.post(
                "/api/auth/forgot-password",
                json={"email": REGISTERED_EMAIL},
            )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.json()["email_dispatched"])
        joined_logs = "\n".join(captured.output)
        self.assertNotIn("?token=", joined_logs)
        self.assertNotIn(REGISTERED_EMAIL, joined_logs)

    @patch.dict(
        os.environ,
        {
            "RESET_EMAIL_MODE": "smtp",
            "SMTP_HOST": "smtp.example.org",
            "SMTP_PORT": "587",
            "SMTP_USERNAME": "mailer@example.org",
            "SMTP_PASSWORD": "smtp-secret-value",
            "SMTP_FROM_EMAIL": "no-reply@mediraksha.org",
        },
        clear=False,
    )
    @patch("app.services.email_service.smtplib.SMTP")
    def test_smtp_delivery_failure_returns_503_and_cleans_up_token(self, mock_smtp):
        mock_smtp.return_value.__enter__.return_value.send_message.side_effect = (
            smtplib.SMTPException("Connection refused")
        )
        resp = self.client.post(
            "/api/auth/forgot-password",
            json={"email": REGISTERED_EMAIL},
        )
        self.assertEqual(resp.status_code, 503)
        self.assertIsNone(self._get_latest_token_record())

    def test_invalid_token_rejected(self):
        resp = self.client.post(
            "/api/auth/reset-password",
            json={
                "token": "completely-invalid-reset-token-1234567890",
                "new_password": TEST_NEW_PASSWORD,
                "confirm_password": TEST_NEW_PASSWORD,
            },
        )
        self.assertEqual(resp.status_code, 400)

    def test_expired_token_rejected(self):
        raw_token = auth_api.generate_reset_token()
        db = self.SessionLocal()
        db.add(
            PasswordResetToken(
                token_hash=auth_api.hash_reset_token(raw_token),
                user_id="user-reset-1",
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
                used_at=None,
            )
        )
        db.commit()
        db.close()

        resp = self.client.post(
            "/api/auth/reset-password",
            json={
                "token": raw_token,
                "new_password": TEST_NEW_PASSWORD,
                "confirm_password": TEST_NEW_PASSWORD,
            },
        )
        self.assertEqual(resp.status_code, 400)

    def test_incorrect_password_confirmation_rejected(self):
        raw_token = auth_api.generate_reset_token()
        db = self.SessionLocal()
        db.add(
            PasswordResetToken(
                token_hash=auth_api.hash_reset_token(raw_token),
                user_id="user-reset-1",
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=20),
                used_at=None,
            )
        )
        db.commit()
        db.close()

        resp = self.client.post(
            "/api/auth/reset-password",
            json={
                "token": raw_token,
                "new_password": TEST_NEW_PASSWORD,
                "confirm_password": "Mismatch#Password99",
            },
        )
        self.assertEqual(resp.status_code, 422)

    def test_successful_reset_single_use_and_login_with_new_vs_old_password(self):
        raw_token = auth_api.generate_reset_token()
        extra_unused_token = auth_api.generate_reset_token()
        db = self.SessionLocal()
        now = datetime.now(timezone.utc)
        db.add_all(
            [
                PasswordResetToken(
                    token_hash=auth_api.hash_reset_token(raw_token),
                    user_id="user-reset-1",
                    expires_at=now + timedelta(minutes=20),
                    used_at=None,
                ),
                PasswordResetToken(
                    token_hash=auth_api.hash_reset_token(extra_unused_token),
                    user_id="user-reset-1",
                    expires_at=now + timedelta(minutes=20),
                    used_at=None,
                ),
            ]
        )
        db.commit()
        db.close()

        reset_resp = self.client.post(
            "/api/auth/reset-password",
            json={
                "token": raw_token,
                "new_password": TEST_NEW_PASSWORD,
                "confirm_password": TEST_NEW_PASSWORD,
            },
        )
        self.assertEqual(reset_resp.status_code, 200)
        self.assertTrue(reset_resp.json()["success"])

        db = self.SessionLocal()
        user = db.query(User).filter(User.id == "user-reset-1").first()
        self.assertTrue(user.password_hash.startswith("$argon2"))
        self.assertTrue(verify_password(TEST_NEW_PASSWORD, user.password_hash))
        other_record = (
            db.query(PasswordResetToken)
            .filter(
                PasswordResetToken.token_hash
                == auth_api.hash_reset_token(extra_unused_token)
            )
            .first()
        )
        self.assertIsNone(other_record)
        db.close()

        reuse_resp = self.client.post(
            "/api/auth/reset-password",
            json={
                "token": raw_token,
                "new_password": "AnotherStrong#Password3",
                "confirm_password": "AnotherStrong#Password3",
            },
        )
        self.assertEqual(reuse_resp.status_code, 400)

        old_login = self.client.post(
            "/api/auth/login",
            json={"email": REGISTERED_EMAIL, "password": TEST_OLD_PASSWORD},
        )
        self.assertEqual(old_login.status_code, 401)

        new_login = self.client.post(
            "/api/auth/login",
            json={"email": REGISTERED_EMAIL, "password": TEST_NEW_PASSWORD},
        )
        self.assertEqual(new_login.status_code, 200)
        self.assertTrue(new_login.json()["success"])
        self.assertTrue(bool(new_login.json()["access_token"]))

    @patch.dict(
        os.environ,
        {
            "RESEND_API_KEY": "",
            "RESET_EMAIL_MODE": "console",
            "RESET_RATE_LIMIT_MAX_REQUESTS": "3",
            "RESET_RATE_LIMIT_WINDOW_SECONDS": "60",
        },
        clear=False,
    )
    def test_forgot_password_rate_limiting(self):
        for _ in range(3):
            resp = self.client.post(
                "/api/auth/forgot-password",
                json={"email": UNREGISTERED_EMAIL},
            )
            self.assertEqual(resp.status_code, 200)

        blocked = self.client.post(
            "/api/auth/forgot-password",
            json={"email": UNREGISTERED_EMAIL},
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertIn("retry-after", blocked.headers)


if __name__ == "__main__":
    unittest.main()
