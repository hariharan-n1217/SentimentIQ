"""
Stage B test suite: Live e-commerce scraper, short URL resolution, multi-page
extraction, error handling, category-smart fallback, and Flask ingestion UI.
All HTTP calls are mocked against saved HTML fixtures under tests/fixtures/.
"""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import requests

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app, db
from app.models import User, Product, Review
from app.utils.scraper import (
    resolve_short_url,
    _is_valid_title,
    fetch_reviews_structured,
    generate_mock_live_reviews,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _load_fixture(name: str) -> bytes:
    return (FIXTURES_DIR / name).read_bytes()


class FakeResponse:
    def __init__(self, url: str, content: bytes = b"", status_code: int = 200):
        self.url = url
        self.content = content
        self.text = content.decode("utf-8", errors="ignore")
        self.status_code = status_code


class StageBScraperTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "stage-b-test-key",
        })

        self.ctx = self.app.app_context()
        self.ctx.push()
        db.create_all()

        self.admin = User.query.filter_by(username="admin").first()
        if not self.admin:
            self.admin = User(
                full_name="Admin User",
                username="admin",
                email="admin@sentimentiq.local",
                role="admin",
                is_active=True,
            )
            db.session.add(self.admin)
        self.admin.set_password("Admin@123")
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.ctx.pop()

    def _login_admin(self):
        return self.client.post(
            "/auth/login",
            data={"identifier": "admin", "password": "Admin@123"},
            follow_redirects=True,
        )

    def test_short_url_resolution_amazon_and_flipkart(self):
        full_amazon = "https://www.amazon.in/NUBWO-U3-Gaming-Headset-Microphone/dp/B087654321"
        full_flipkart = "https://www.flipkart.com/nubwo-u3-gaming-headset/p/itm123456"

        def fake_get(url, headers=None, allow_redirects=True, timeout=None):
            if "amzn.in" in url:
                return FakeResponse(full_amazon, _load_fixture("amazon_product.html"))
            if "dl.flipkart.com" in url:
                return FakeResponse(full_flipkart, _load_fixture("flipkart_product.html"))
            return FakeResponse(url, b"", 404)

        with patch("app.utils.scraper.requests.get", side_effect=fake_get) as mock_get:
            res_url, _, _, _ = resolve_short_url("https://amzn.in/d/0Acpzuhj")
            self.assertEqual(res_url, full_amazon)
            self.assertTrue(mock_get.call_args.kwargs.get("allow_redirects"))

            res_fk, _, _, _ = resolve_short_url("https://dl.flipkart.com/s/xyz999")
            self.assertEqual(res_fk, full_flipkart)

    def test_title_validation_rejects_short_ids_and_asins(self):
        self.assertFalse(_is_valid_title("0Acpzuhj"))
        self.assertFalse(_is_valid_title("B087654321"))
        self.assertFalse(_is_valid_title("Amazon.in"))
        self.assertFalse(_is_valid_title(""))
        self.assertTrue(_is_valid_title("NUBWO U3 Gaming Headset with Microphone"))

    def test_amazon_multipage_reviews_ratings_badge_and_dedup(self):
        main_html = _load_fixture("amazon_product.html")
        page_html = _load_fixture("amazon_reviews_p2.html")
        resolved = "https://www.amazon.in/NUBWO-U3-Gaming-Headset/dp/B08NUBWOU3"

        def fake_get(url, headers=None, allow_redirects=True, timeout=None):
            if "amzn.in" in url or "/dp/" in url:
                return FakeResponse(resolved, main_html, 200)
            if "/product-reviews/" in url and "pageNumber=1" in url:
                return FakeResponse(url, page_html, 200)
            return FakeResponse(url, b"<html><body></body></html>", 200)

        with patch("app.utils.scraper.requests.get", side_effect=fake_get):
            data = fetch_reviews_structured("https://amzn.in/d/0Acpzuhj", max_reviews=25)

        self.assertEqual(data["extraction_status"], "LIVE_SUCCESS")
        self.assertEqual(data["source"], "LIVE_SCRAPED")
        self.assertEqual(data["product_title"], "NUBWO U3 Gaming Headset with Microphone")
        self.assertEqual(data["total_ratings"], 2806)
        self.assertEqual(data["total_ratings_display"], "2,806")
        # 3 on main page + 3 on pageNumber=1 where 1 is duplicate => 5 unique reviews
        self.assertEqual(len(data["reviews"]), 5)
        self.assertTrue(all(1 <= r["rating"] <= 5 and isinstance(r["rating"], int) for r in data["reviews"]))

    def test_flipkart_scraping_selectors(self):
        fk_html = _load_fixture("flipkart_product.html")
        resolved = "https://www.flipkart.com/nubwo-u3-headset/p/itm9988"

        def fake_get(url, headers=None, allow_redirects=True, timeout=None):
            return FakeResponse(resolved, fk_html, 200)

        with patch("app.utils.scraper.requests.get", side_effect=fake_get):
            data = fetch_reviews_structured("https://dl.flipkart.com/s/test123", max_reviews=25)

        self.assertEqual(data["extraction_status"], "LIVE_SUCCESS")
        self.assertEqual(data["source"], "LIVE_SCRAPED")
        self.assertEqual(data["product_title"], "NUBWO U3 Stereo Gaming Headset")
        self.assertEqual(data["total_ratings"], 4120)
        self.assertEqual(len(data["reviews"]), 2)

    def test_captcha_block_returns_explicit_status_and_separates_sample_data(self):
        captcha_html = _load_fixture("amazon_captcha.html")
        resolved = "https://www.amazon.in/NUBWO-U3-Gaming-Headset/dp/B08NUBWOU3"

        def fake_get(url, headers=None, allow_redirects=True, timeout=None):
            return FakeResponse(resolved, captcha_html, 200)

        with patch("app.utils.scraper.requests.get", side_effect=fake_get):
            strict_data = fetch_reviews_structured("https://amzn.in/d/0Acpzuhj", allow_fallback=False)
            fallback_data = fetch_reviews_structured("https://amzn.in/d/0Acpzuhj", allow_fallback=True)

        self.assertEqual(strict_data["extraction_status"], "BLOCKED_CAPTCHA")
        self.assertEqual(strict_data["source"], "NONE")
        self.assertEqual(strict_data["reviews"], [])

        self.assertEqual(fallback_data["extraction_status"], "BLOCKED_CAPTCHA")
        self.assertEqual(fallback_data["source"], "SAMPLE_DATA")
        self.assertTrue(15 <= len(fallback_data["reviews"]) <= 20)
        combined = " ".join(r["text"].lower() for r in fallback_data["reviews"])
        self.assertTrue(any(kw in combined for kw in ("mic", "sound", "audio", "headset", "ear")))

    def test_error_statuses_timeout_http_error_unsupported_title_not_found(self):
        bad = fetch_reviews_structured("https://example.org/item/123", allow_fallback=True)
        self.assertEqual(bad["extraction_status"], "UNSUPPORTED_URL")
        self.assertEqual(bad["source"], "NONE")
        self.assertEqual(bad["reviews"], [])

        with patch("app.utils.scraper.requests.get", side_effect=requests.exceptions.Timeout("timed out")):
            t_out = fetch_reviews_structured(
                "https://www.amazon.in/NUBWO-U3-Gaming-Headset/dp/B08NUBWOU3",
                allow_fallback=False,
            )
        self.assertEqual(t_out["extraction_status"], "TIMEOUT")
        self.assertEqual(t_out["source"], "NONE")

        with patch(
            "app.utils.scraper.requests.get",
            return_value=FakeResponse("https://www.amazon.in/NUBWO-U3-Gaming-Headset/dp/B08NUBWOU3", b"Internal Server Error", 500),
        ):
            http_err = fetch_reviews_structured(
                "https://www.amazon.in/NUBWO-U3-Gaming-Headset/dp/B08NUBWOU3",
                allow_fallback=False,
            )
        self.assertEqual(http_err["extraction_status"], "HTTP_ERROR")
        self.assertEqual(http_err["source"], "NONE")

        with patch(
            "app.utils.scraper.requests.get",
            return_value=FakeResponse("https://www.amazon.in/dp/B08NUBWOU3", b"<html><title>Amazon.in</title><body></body></html>", 200),
        ):
            no_title = fetch_reviews_structured("https://amzn.in/d/0Acpzuhj", allow_fallback=True)
        self.assertEqual(no_title["extraction_status"], "TITLE_NOT_FOUND")
        self.assertEqual(no_title["source"], "NONE")

    def test_category_smart_fallback_audio_headset_has_18_relevant_reviews(self):
        reviews = generate_mock_live_reviews(
            "NUBWO U3 Gaming Headset with Microphone",
            "https://www.amazon.in/dp/B08NUBWOU3",
            count=18,
        )
        self.assertEqual(len(reviews), 18)
        combined = " ".join(r["text"].lower() for r in reviews)
        self.assertIn("mic", combined)
        self.assertIn("ear", combined)
        self.assertNotIn("leather jacket", combined)

    def test_dashboard_live_scrape_route_displays_total_ratings_and_source_badge(self):
        self._login_admin()
        main_html = _load_fixture("amazon_product.html")
        page_html = _load_fixture("amazon_reviews_p2.html")
        resolved = "https://www.amazon.in/NUBWO-U3-Gaming-Headset/dp/B08NUBWOU3"

        def fake_get(url, headers=None, allow_redirects=True, timeout=None):
            if "amzn.in" in url or "/dp/" in url:
                return FakeResponse(resolved, main_html, 200)
            if "/product-reviews/" in url and "pageNumber=1" in url:
                return FakeResponse(url, page_html, 200)
            return FakeResponse(url, b"<html><body></body></html>", 200)

        before_count = Review.query.count()
        with patch("app.utils.scraper.requests.get", side_effect=fake_get):
            resp = self.client.post(
                "/admin/scrape-live-link",
                data={"live_url": "https://amzn.in/d/0Acpzuhj"},
                follow_redirects=True,
            )

        self.assertEqual(resp.status_code, 200)
        body = resp.get_data(as_text=True)
        self.assertIn("Total Marketplace Ratings: 2,806 (Sampled Top Reviews Analyzed)", body)
        self.assertIn("Verified Live Scraped Reviews", body)
        self.assertEqual(Product.query.filter(Product.name.ilike("%NUBWO U3%")).count(), 1)
        self.assertEqual(Review.query.count(), before_count + 5)


if __name__ == "__main__":
    unittest.main()

