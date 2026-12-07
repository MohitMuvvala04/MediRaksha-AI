import json
import re
import unittest
from pathlib import Path

from app import config as app_config
from app.database import normalize_database_url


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


if __name__ == "__main__":
    unittest.main()
