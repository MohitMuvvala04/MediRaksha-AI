import json
import os
import re
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import config as app_config
from app.database import build_postgres_connect_args, normalize_database_url
from app.main import app, allowed_origins


BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent


class TestDeploymentReadinessConfig(unittest.TestCase):
    def test_requirements_has_required_auth_and_no_duplicates(self):
        req_file = BACKEND_DIR / "requirements.txt"
        lines = [
            line.strip()
            for line in req_file.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]

        seen = {}
        for line in lines:
            pkg_name = re.split(r"[=<>!~]", line, maxsplit=1)[0].strip().lower()
            self.assertNotIn(pkg_name, seen, f"Duplicate requirement: {pkg_name}")
            seen[pkg_name] = line

        for expected in (
            "pyjwt",
            "pwdlib",
            "argon2-cffi",
            "argon2-cffi-bindings",
            "psycopg",
            "psycopg-binary",
            "fastapi",
            "uvicorn",
            "requests",
            "sqlalchemy",
        ):
            self.assertIn(expected, seen)

    def test_normalize_database_url_converts_render_schemes_and_preserves_drivers(self):
        self.assertEqual(
            normalize_database_url("postgres://u:p@host:5432/db"),
            "postgresql+psycopg://u:p@host:5432/db",
        )
        self.assertEqual(
            normalize_database_url("postgresql://u:p@host:5432/db?sslmode=require"),
            "postgresql+psycopg://u:p@host:5432/db?sslmode=require",
        )
        self.assertEqual(
            normalize_database_url("postgresql+psycopg://u:p@host:5432/db"),
            "postgresql+psycopg://u:p@host:5432/db",
        )
        self.assertEqual(
            normalize_database_url("postgresql+psycopg2://u:p@host:5432/db"),
            "postgresql+psycopg2://u:p@host:5432/db",
        )
        self.assertEqual(
            normalize_database_url("sqlite:///./local.db"),
            "sqlite:///./local.db",
        )
        with self.assertRaises(RuntimeError):
            normalize_database_url("")

        with self.assertRaises(RuntimeError):
            normalize_database_url("postgresql:///mediraksha")

        with patch.dict(os.environ, {"RENDER": "true"}, clear=False):
            with self.assertRaises(RuntimeError):
                normalize_database_url("postgresql://u:p@127.0.0.1:5432/mediraksha")

    def test_neon_pooled_connect_args_and_local_postgres_preservation(self):
        neon_pooled = normalize_database_url(
            "postgresql://user:pass@ep-cool-mode-12345-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
        )
        self.assertEqual(
            neon_pooled,
            "postgresql+psycopg://user:pass@ep-cool-mode-12345-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require&channel_binding=require",
        )
        self.assertEqual(
            build_postgres_connect_args(neon_pooled),
            {"prepare_threshold": None},
        )

        neon_no_ssl = "postgresql+psycopg://user:pass@ep-cool-mode-12345-pooler.us-east-2.aws.neon.tech/neondb"
        self.assertEqual(
            build_postgres_connect_args(neon_no_ssl),
            {"sslmode": "require", "prepare_threshold": None},
        )

        local_url = normalize_database_url("postgresql://postgres:pass@localhost:5432/mediraksha")
        self.assertEqual(
            local_url,
            "postgresql+psycopg://postgres:pass@localhost:5432/mediraksha",
        )
        self.assertEqual(build_postgres_connect_args(local_url), {})

    def test_data_dir_resolves_relative_to_config_and_contains_csv_files(self):
        expected_dir = Path(app_config.__file__).resolve().parent / "data"
        self.assertEqual(app_config.DATA_DIR, expected_dir)
        self.assertTrue(app_config.DATA_DIR.is_dir())

        for filename in (
            "facilities.csv",
            "medicines.csv",
            "consumption_history.csv",
            "inventory_batches.csv",
            "stockout_predictions.csv",
            "expiry_intelligence.csv",
            "transfer_proposals.csv",
            "procurement_recommendations.csv",
            "demand_forecasts.csv",
            "forecast_model_comparison.csv",
        ):
            self.assertTrue(
                (app_config.DATA_DIR / filename).is_file(),
                f"Missing data CSV: {filename}",
            )

    def test_vercel_spa_rewrite_and_frontend_env_example(self):
        vercel_file = REPO_ROOT / "frontend" / "vercel.json"
        self.assertTrue(vercel_file.is_file())
        data = json.loads(vercel_file.read_text(encoding="utf-8"))
        rewrites = data.get("rewrites", [])
        self.assertGreaterEqual(len(rewrites), 1)
        rule = rewrites[0]
        self.assertEqual(rule.get("destination"), "/index.html")

        pattern = re.compile(f"^{rule['source']}$")
        for spa_route in ("/login", "/forgot-password", "/reset-password", "/dashboard"):
            self.assertIsNotNone(pattern.match(spa_route), f"Should rewrite {spa_route}")

        for asset_path in ("/assets/index-123.js", "/favicon.svg", "/icons.svg", "/robots.txt"):
            self.assertIsNone(pattern.match(asset_path), f"Should not rewrite {asset_path}")

        env_example = REPO_ROOT / "frontend" / ".env.example"
        self.assertTrue(env_example.is_file())
        self.assertIn(
            "VITE_API_URL=https://your-render-backend.onrender.com",
            env_example.read_text(encoding="utf-8"),
        )


class TestCorsConfiguration(unittest.TestCase):
    VERCEL_ORIGIN = "https://frontend-kohl-five-18.vercel.app"

    def setUp(self):
        self.client = TestClient(app)

    def test_allowed_origins_contains_vercel_without_wildcard(self):
        self.assertIn(self.VERCEL_ORIGIN, allowed_origins)
        self.assertNotIn("*", allowed_origins)

    def test_options_preflight_succeeds_for_vercel_origin(self):
        resp = self.client.options(
            "/api/auth/login",
            headers={
                "Origin": self.VERCEL_ORIGIN,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Authorization, Content-Type",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            resp.headers.get("access-control-allow-origin"),
            self.VERCEL_ORIGIN,
        )
        self.assertEqual(
            resp.headers.get("access-control-allow-credentials"),
            "true",
        )
        allow_methods = resp.headers.get("access-control-allow-methods", "")
        for method in ("GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"):
            self.assertIn(method, allow_methods)
        allow_headers = resp.headers.get("access-control-allow-headers", "").lower()
        self.assertIn("authorization", allow_headers)
        self.assertIn("content-type", allow_headers)

    def test_standard_request_includes_cors_headers_for_vercel_and_blocks_unknown_origin(self):
        allowed_resp = self.client.get(
            "/",
            headers={"Origin": self.VERCEL_ORIGIN},
        )
        self.assertEqual(allowed_resp.status_code, 200)
        self.assertEqual(
            allowed_resp.headers.get("access-control-allow-origin"),
            self.VERCEL_ORIGIN,
        )
        self.assertEqual(
            allowed_resp.headers.get("access-control-allow-credentials"),
            "true",
        )

        disallowed_resp = self.client.options(
            "/api/auth/login",
            headers={
                "Origin": "https://untrusted.example.com",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        self.assertEqual(disallowed_resp.status_code, 400)
        self.assertIsNone(disallowed_resp.headers.get("access-control-allow-origin"))


if __name__ == "__main__":
    unittest.main()
