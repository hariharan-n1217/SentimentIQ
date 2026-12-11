"""
STAGE A Verification Test Suite
Tests Phase 0 (Audit), Phase 1 (Routing & BuildError), and Phase 2 (Mobile UI & Static CSS Review).
"""
import unittest
import os
import re

from app import create_app, db
from app.models import User, Product, Category, Review
from app.services.products import create_product


class StageATests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = create_app({
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "stage-a-test-key",
        })
        cls.client = cls.app.test_client()

        with cls.app.app_context():
            db.create_all()

            cat = Category.query.filter_by(name="Electronics").first()
            if not cat:
                cat = Category(name="Electronics", description="Gadgets and gear")
                db.session.add(cat)
                db.session.commit()

            admin = User.query.filter_by(username="admin").first()
            if not admin:
                admin = User(
                    full_name="Admin User",
                    username="admin",
                    email="admin@test.com",
                    role="admin",
                    is_active=True,
                )
                admin.set_password("Admin@1234")
                db.session.add(admin)
                db.session.commit()

            cls.cat_id = cat.id
            cls.admin_id = admin.id

    def login_admin(self):
        return self.client.post("/auth/login", data={
            "identifier": "admin",
            "password": "Admin@1234",
        }, follow_redirects=True)

    def test_phase1_url_scan_zero_unresolved(self):
        """Phase 1: Scan all templates and python files for unresolved url_for calls."""
        endpoints = {rule.endpoint for rule in self.app.url_map.iter_rules()}
        endpoints.add("static")

        url_pattern = re.compile(r"url_for\(\s*['\"]([^'\"]+)['\"]")
        unresolved = []

        for root, dirs, files in os.walk("app/templates"):
            for file in files:
                if file.endswith((".html", ".j2", ".jinja2")):
                    path = os.path.join(root, file)
                    with open(path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    matches = url_pattern.findall(content)
                    for ep in matches:
                        if ep not in endpoints:
                            unresolved.append((path, ep))

        for root, dirs, files in os.walk("app"):
            for file in files:
                if file.endswith(".py"):
                    path = os.path.join(root, file)
                    with open(path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    matches = url_pattern.findall(content)
                    for ep in matches:
                        if ep not in endpoints:
                            unresolved.append((path, ep))

        self.assertEqual(len(unresolved), 0, f"Unresolved endpoints found: {unresolved}")

    def test_phase1_admin_products_listing_renders(self):
        """Phase 1: Product listing (/admin/products) renders with 200 OK without BuildError."""
        self.login_admin()
        res = self.client.get("/admin/products")
        self.assertEqual(res.status_code, 200)
        self.assertIn(b"Product Management", res.data)
        # Ensure no BuildError occurred
        self.assertNotIn(b"BuildError", res.data)

    def test_phase1_product_lifecycle_routes(self):
        """Phase 1: Verify view, edit, status-toggle, and delete routes work cleanly without 500s."""
        self.login_admin()
        with self.app.app_context():
            prod, err = create_product(
                name="Lifecycle Test Product",
                category_id=self.cat_id,
                creator_id=self.admin_id,
                brand="TestBrand",
                price=89.99,
            )
            self.assertIsNone(err)
            pid = prod.id

        # 1. View / Analytics route
        res_view = self.client.get(f"/dashboard/?product_id={pid}")
        self.assertEqual(res_view.status_code, 200)

        # 2. Edit GET route
        res_edit_get = self.client.get(f"/admin/products/edit/{pid}")
        self.assertEqual(res_edit_get.status_code, 200)
        self.assertIn(b"Edit Product", res_edit_get.data)

        # 3. Edit POST route
        res_edit_post = self.client.post(f"/admin/products/edit/{pid}", data={
            "name": "Updated Lifecycle Product",
            "category_id": self.cat_id,
            "brand": "UpdatedBrand",
            "price": "99.99",
            "is_active": "y",
        }, follow_redirects=True)
        self.assertEqual(res_edit_post.status_code, 200)

        # 4. Delete POST route (admin.delete_product_route)
        res_del = self.client.post(f"/admin/products/delete/{pid}", follow_redirects=True)
        self.assertEqual(res_del.status_code, 200)
        self.assertIn(b"Product deleted.", res_del.data)

        # 5. User status toggle route
        with self.app.app_context():
            user = User.query.filter_by(username="manager").first()
            uid = user.id if user else self.admin_id

        if uid != self.admin_id:
            res_toggle = self.client.post(f"/admin/users/toggle/{uid}", follow_redirects=True)
            self.assertEqual(res_toggle.status_code, 200)

    def test_phase2_static_css_and_template_audit(self):
        """Phase 2: Static audit for mobile responsiveness, blur removal, and drawer accessibility."""
        with open("app/static/css/style.css", "r", encoding="utf-8") as f:
            css = f.read()

        # A. Blur removal: sidebar-backdrop must not use backdrop-filter: blur
        self.assertNotIn("backdrop-filter: blur(8px)", css)
        self.assertIn(".sidebar-backdrop", css)

        # B. Overflow rules
        self.assertIn("overflow-x: hidden", css)
        self.assertIn("body.sidebar-open", css)

        # C. Mobile Topbar rules at <=768px
        self.assertIn("@media (max-width: 768px)", css)
        self.assertIn(".topnav-date", css)
        self.assertIn(".cmd-k-trigger", css)

        # D. ARIA in base.html
        with open("app/templates/base.html", "r", encoding="utf-8") as f:
            base_html = f.read()

        self.assertIn('aria-label="Toggle Navigation"', base_html)
        self.assertIn('aria-expanded="false"', base_html)
        self.assertIn('aria-controls="sidebar"', base_html)
        self.assertIn('aria-label="Main Navigation"', base_html)
        self.assertIn('closeSidebar()', base_html)
        self.assertIn("sidebar.setAttribute('aria-hidden'", base_html)


if __name__ == "__main__":
    unittest.main()

