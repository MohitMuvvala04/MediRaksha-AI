import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import requests
from fastapi.testclient import TestClient

from app.main import app
from app.services import unsplash_service
from app.services.security import get_current_user


def _fake_user(role: str = "DISTRICT_ADMIN", facility_id: str | None = None):
    return SimpleNamespace(
        id="user-test-1",
        username="test_user",
        role=role,
        facility_id=facility_id,
        is_active=True,
    )


def _mock_unsplash_response(status_code: int = 200, payload: dict | None = None, headers: dict | None = None):
    resp = MagicMock()
    resp.status_code = status_code
    resp.headers = headers or {}
    if payload is not None:
        resp.json.return_value = payload
    else:
        resp.json.side_effect = ValueError("No JSON")
    return resp


SAMPLE_UNSPLASH_PAYLOAD = {
    "total": 42,
    "results": [
        {
            "id": "photo-abc-123",
            "alt_description": "Modern district hospital exterior",
            "description": None,
            "width": 4000,
            "height": 2667,
            "color": "#0e2a47",
            "urls": {
                "thumb": "https://images.unsplash.com/photo-abc-123?w=200",
                "small": "https://images.unsplash.com/photo-abc-123?w=400",
                "regular": "https://images.unsplash.com/photo-abc-123?w=1080",
                "full": "https://images.unsplash.com/photo-abc-123?q=85",
            },
            "user": {
                "name": "Dr. Asha Rao",
                "username": "asharao",
                "links": {
                    "html": "https://unsplash.com/@asharao",
                },
            },
            "links": {
                "html": "https://unsplash.com/photos/photo-abc-123",
            },
        }
    ],
}


class TestUnsplashIntegration(unittest.TestCase):
    def setUp(self):
        unsplash_service.clear_unsplash_cache()
        self.client = TestClient(app)
        app.dependency_overrides[get_current_user] = lambda: _fake_user("DISTRICT_ADMIN")

    def tearDown(self):
        app.dependency_overrides.clear()
        unsplash_service.clear_unsplash_cache()

    def test_requires_authentication(self):
        app.dependency_overrides.clear()
        resp = self.client.get("/api/media/healthcare-images?category=Hospital")
        self.assertIn(resp.status_code, (401, 403))

    def test_rejects_unauthorized_role(self):
        app.dependency_overrides[get_current_user] = lambda: _fake_user("GUEST_VIEWER")
        resp = self.client.get("/api/media/healthcare-images?category=Hospital")
        self.assertEqual(resp.status_code, 403)

    def test_list_categories_returns_all_five(self):
        resp = self.client.get("/api/media/categories")
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body["success"])
        labels = [item["label"] for item in body["categories"]]
        self.assertEqual(
            labels,
            [
                "Hospital",
                "Healthcare facility",
                "Pharmacy",
                "Pharmaceutical warehouse",
                "Healthcare professionals",
            ],
        )

    @patch.dict(os.environ, {"UNSPLASH_ACCESS_KEY": ""}, clear=False)
    def test_missing_api_key_handled_gracefully(self):
        resp = self.client.get("/api/media/healthcare-images?category=Hospital")
        self.assertEqual(resp.status_code, 503)
        detail = resp.json()["detail"]
        self.assertFalse(detail["success"])
        self.assertEqual(detail["error_code"], "UNSPLASH_NOT_CONFIGURED")

    @patch.dict(os.environ, {"UNSPLASH_ACCESS_KEY": "dummy-secret-test-token"}, clear=False)
    @patch("app.services.unsplash_service.requests.get")
    def test_all_five_categories_supported_and_normalized(self, mock_get):
        mock_get.return_value = _mock_unsplash_response(200, SAMPLE_UNSPLASH_PAYLOAD)
        variants = [
            ("Hospital", "hospital"),
            ("Healthcare facility", "healthcare_facility"),
            ("Pharmacy", "pharmacy"),
            ("Pharmaceutical warehouse", "pharmaceutical_warehouse"),
            ("Healthcare professionals", "healthcare_professionals"),
        ]
        for raw, expected_key in variants:
            resp = self.client.get(
                "/api/media/healthcare-images",
                params={"category": raw, "per_page": 3},
            )
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertEqual(body["category"], expected_key)
            self.assertEqual(body["source"], "Unsplash")
            self.assertGreaterEqual(body["count"], 1)
            self.assertNotIn("dummy-secret-test-token", resp.text)

    @patch.dict(os.environ, {"UNSPLASH_ACCESS_KEY": "dummy-secret-test-token"}, clear=False)
    @patch("app.services.unsplash_service.requests.get")
    def test_response_contains_urls_photographer_and_attribution_without_secret(self, mock_get):
        mock_get.return_value = _mock_unsplash_response(200, SAMPLE_UNSPLASH_PAYLOAD)
        resp = self.client.get("/api/media/healthcare-images?category=Pharmacy")
        self.assertEqual(resp.status_code, 200)

        # Ensure key passed only via Authorization header, never in URL query params
        _, call_kwargs = mock_get.call_args
        self.assertEqual(
            call_kwargs["headers"]["Authorization"],
            "Client-ID dummy-secret-test-token",
        )
        self.assertNotIn("client_id", call_kwargs["params"])
        self.assertNotIn("dummy-secret-test-token", resp.text)

        img = resp.json()["images"][0]
        self.assertEqual(img["urls"]["regular"], "https://images.unsplash.com/photo-abc-123?w=1080")
        self.assertEqual(img["photographer"]["name"], "Dr. Asha Rao")
        self.assertIn("utm_source=mediraksha_ai", img["photographer"]["profile_url"])
        self.assertIn("utm_source=mediraksha_ai", img["attribution"]["photo_url"])
        self.assertIn("Photo by Dr. Asha Rao on Unsplash", img["attribution"]["credit_text"])

    @patch.dict(os.environ, {"UNSPLASH_ACCESS_KEY": "dummy-secret-test-token"}, clear=False)
    @patch("app.services.unsplash_service.requests.get")
    def test_caching_prevents_repeated_upstream_calls(self, mock_get):
        mock_get.return_value = _mock_unsplash_response(200, SAMPLE_UNSPLASH_PAYLOAD)

        first = self.client.get("/api/media/healthcare-images?category=Hospital&per_page=6")
        second = self.client.get("/api/media/healthcare-images?category=hospital&per_page=6")

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertFalse(first.json()["cached"])
        self.assertTrue(second.json()["cached"])
        self.assertEqual(mock_get.call_count, 1)

    @patch.dict(os.environ, {"UNSPLASH_ACCESS_KEY": "dummy-secret-test-token"}, clear=False)
    @patch("app.services.unsplash_service.requests.get")
    def test_rate_limit_429_and_403_zero_remaining_handled_gracefully(self, mock_get):
        mock_get.return_value = _mock_unsplash_response(
            429,
            {"errors": ["Rate Limit Exceeded"]},
            headers={"Retry-After": "120"},
        )
        resp = self.client.get("/api/media/healthcare-images?category=Hospital")
        self.assertEqual(resp.status_code, 429)
        self.assertEqual(resp.headers.get("retry-after"), "120")
        self.assertEqual(resp.json()["detail"]["error_code"], "UNSPLASH_RATE_LIMITED")

        unsplash_service.clear_unsplash_cache()
        mock_get.return_value = _mock_unsplash_response(
            403,
            {"errors": ["Rate Limit Exceeded"]},
            headers={"X-Ratelimit-Remaining": "0"},
        )
        resp2 = self.client.get("/api/media/healthcare-images?category=Pharmacy")
        self.assertEqual(resp2.status_code, 429)

    @patch.dict(os.environ, {"UNSPLASH_ACCESS_KEY": "dummy-secret-test-token"}, clear=False)
    @patch("app.services.unsplash_service.requests.get")
    def test_upstream_timeout_and_error_handled_without_leaking_key(self, mock_get):
        mock_get.side_effect = requests.Timeout("timed out")
        resp = self.client.get("/api/media/healthcare-images?category=Pharmacy")
        self.assertEqual(resp.status_code, 504)
        self.assertNotIn("dummy-secret-test-token", resp.text)

        unsplash_service.clear_unsplash_cache()
        mock_get.side_effect = None
        mock_get.return_value = _mock_unsplash_response(401, {"errors": ["OAuth error"]})
        resp2 = self.client.get("/api/media/healthcare-images?category=Hospital")
        self.assertEqual(resp2.status_code, 502)
        self.assertEqual(resp2.json()["detail"]["error_code"], "UNSPLASH_AUTH_ERROR")
        self.assertNotIn("dummy-secret-test-token", resp2.text)

    def test_invalid_category_returns_400(self):
        resp = self.client.get("/api/media/healthcare-images?category=SportsCar")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(resp.json()["detail"]["error_code"], "UNSPLASH_INVALID_REQUEST")


if __name__ == "__main__":
    unittest.main()
