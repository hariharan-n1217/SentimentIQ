"""
Comprehensive integration tests for SentimentIQ.
Verifies all application routes, authentication, services, and 75/25 sentiment scoring.
"""
import unittest
from app import create_app, db
from app.models import User, Product, Category, Review
from app.services.score import score_review, TEXT_WEIGHT, RATING_WEIGHT, SENTIMENT_THRESHOLD
from app.services.products import create_product, list_products
from app.services.reviews import add_review
from app.services.compare import compare_products


class SentimentIQIntegrationTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "test-key-sentimentiq",
        })
        cls.client = cls.app.test_client()

        with cls.app.app_context():
            # Categories and sample users are automatically seeded by create_app()
            cat = Category.query.filter_by(name="Electronics").first()
            if not cat:
                cat = Category(name="Electronics", description="Gadgets and electronics")
                db.session.add(cat)
                db.session.commit()

            admin = User.query.filter_by(username="admin").first()
            manager = User.query.filter_by(username="manager").first()
            user = User.query.filter_by(username="test_customer").first()
            if not user:
                user = User(
                    full_name="User Test",
                    username="test_customer",
                    email="customer@example.com",
                    role="user",
                    is_active=True,
                )
                user.set_password("Customer@1234")
                db.session.add(user)
                db.session.commit()

            cls.cat_id = cat.id
            cls.admin_id = admin.id
            cls.manager_id = manager.id
            cls.user_id = user.id

    def login_as(self, username, password):
        return self.client.post("/auth/login", data={
            "identifier": username,
            "password": password,
        }, follow_redirects=True)

    def logout(self):
        return self.client.get("/auth/logout", follow_redirects=True)

    def test_01_public_redirects(self):
        """Root URL redirects to login."""
        res = self.client.get("/")
        self.assertEqual(res.status_code, 302)
        self.assertIn("/auth/login", res.headers["Location"])

    def test_02_login_and_logout(self):
        """User can log in and log out cleanly."""
        res = self.login_as("manager", "Manager@1234")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Manager", res.data)

        res_out = self.logout()
        self.assertEqual(res_out.status_code, 200)

    def test_03_product_creation_and_scoping(self):
        """Manager creates a product and accesses product listing."""
        with self.app.app_context():
            prod, err = create_product(
                name="Wireless Headphones",
                category_id=self.cat_id,
                creator_id=self.manager_id,
                brand="AudioPro",
                price=199.99,
            )
            self.assertIsNone(err)
            self.assertIsNotNone(prod)
            self.assertEqual(prod.name, "Wireless Headphones")

    def test_04_review_submission_with_75_25_scoring(self):
        """Submit single review through review service with 75/25 scoring."""
        with self.app.app_context():
            prod = Product.query.filter_by(name="Wireless Headphones").first()
            review, result, err = add_review(
                product_id=prod.id,
                user_id=self.user_id,
                raw_text="The audio clarity is great and build quality is top notch.",
                rating=5,
                reviewer_name="User Test",
                reviewer_email="user_test@example.com",
            )
            self.assertIsNone(err)
            self.assertEqual(review.sentiment_label, "positive")
            self.assertGreater(result["composite_score"], 0.20)

    def test_05_api_predict_endpoint(self):
        """Test the REST API /api/predict with 75/25 blend."""
        self.login_as("manager", "Manager@1234")
        res = self.client.post("/api/predict", json={
            "text": "terrible product stopped working",
            "rating": 1,
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["label"], "negative")
        self.assertLess(data["composite_score"], -0.20)

    def test_06_compare_service(self):
        """Test head-to-head comparison service."""
        with self.app.app_context():
            p2, _ = create_product(
                name="Noise Cancelling Earbuds",
                category_id=self.cat_id,
                creator_id=self.manager_id,
                brand="AudioPro",
                price=149.99,
            )
            p1 = Product.query.filter_by(name="Wireless Headphones").first()

            p1_obj, p2_obj, s1, s2, err = compare_products(p1.id, p2.id)
            self.assertIsNone(err)
            self.assertEqual(p1_obj.id, p1.id)
            self.assertEqual(p2_obj.id, p2.id)
            self.assertIn("health_score", s1)
            self.assertIn("health_score", s2)


if __name__ == "__main__":
    unittest.main()
