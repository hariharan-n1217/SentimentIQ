"""
SentimentIQ - Text Sentiment Analysis System
Flask Application Package Initializer & Application Factory
"""
import os
from datetime import datetime
from dotenv import load_dotenv
from flask import Flask, redirect, url_for, render_template
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_mail import Mail
from flask_wtf.csrf import CSRFProtect

load_dotenv()

# Extensions bound to application factory
db = SQLAlchemy()
login_manager = LoginManager()
mail = Mail()
csrf = CSRFProtect()


def create_app(config_override=None):
    """
    Application Factory Pattern for SentimentIQ.
    Configures SQLAlchemy, Flask-Login, registers Blueprints, and seeds defaults.
    """
    app = Flask(__name__, template_folder="templates", static_folder="static")

    # ── Application Configuration ─────────────────────────────────────────────
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "sentimentiq-super-secret-key-2024")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    # Uploads & Reports storage
    app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "static", "uploads")
    app.config["REPORTS_FOLDER"] = os.path.join(app.root_path, "static", "reports")
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16 MB max upload
    app.config["ALLOWED_EXTENSIONS"] = {"png", "jpg", "jpeg", "gif", "webp", "csv", "xlsx", "xls"}

    # Database URI determination with graceful SQLite fallback
    db_uri = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://root:password@localhost/sentiment_db"
    )

    if config_override and "SQLALCHEMY_DATABASE_URI" in config_override:
        app.config.update(config_override)
    else:
        if db_uri.startswith("mysql"):
            from sqlalchemy import create_engine, text
            try:
                test_engine = create_engine(db_uri, connect_args={"connect_timeout": 2})
                with test_engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                app.config["SQLALCHEMY_DATABASE_URI"] = db_uri
                app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
                    "pool_recycle": 280,
                    "pool_pre_ping": True,
                }
            except Exception as err:
                sqlite_path = os.path.join(app.instance_path, "sentimentiq.db")
                os.makedirs(app.instance_path, exist_ok=True)
                app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{sqlite_path}"
                app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
                    "pool_pre_ping": True,
                }
                app.logger.warning(
                    f"[SentimentIQ] MySQL connection failed ({err}). "
                    f"Using SQLite database at {sqlite_path}. "
                    f"To use MySQL, set the correct credentials in .env."
                )
        else:
            app.config["SQLALCHEMY_DATABASE_URI"] = db_uri
            app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
                "pool_pre_ping": True,
            }

    if config_override:
        app.config.update(config_override)

    # Ensure necessary filesystem directories exist
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["REPORTS_FOLDER"], exist_ok=True)

    # ── Mail Configuration (Flask-Mail) ───────────────────────────────────────
    app.config["MAIL_SERVER"] = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    app.config["MAIL_PORT"] = int(os.getenv("MAIL_PORT", 587))
    app.config["MAIL_USE_TLS"] = os.getenv("MAIL_USE_TLS", "True").lower() in ("true", "1", "t", "yes")
    app.config["MAIL_USE_SSL"] = os.getenv("MAIL_USE_SSL", "False").lower() in ("true", "1", "t", "yes")
    app.config["MAIL_USERNAME"] = os.getenv("MAIL_USERNAME", "")
    app.config["MAIL_PASSWORD"] = os.getenv("MAIL_PASSWORD", "")
    app.config["MAIL_DEFAULT_SENDER"] = os.getenv(
        "MAIL_DEFAULT_SENDER",
        os.getenv("MAIL_USERNAME", "alerts@sentimentiq.com") or "alerts@sentimentiq.com"
    )

    # ── Extension Initialization ──────────────────────────────────────────────
    db.init_app(app)
    mail.init_app(app)
    csrf.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please log in to access this page."
    login_manager.login_message_category = "warning"

    # ── User Loader Callback for Flask-Login ──────────────────────────────────
    from app.models import User

    @login_manager.user_loader
    def load_user(user_id):
        try:
            return db.session.get(User, int(user_id))
        except Exception:
            return None

    # ── Register Blueprints ────────────────────────────────────────────────────
    from app.routes.auth import auth_bp
    from app.routes.admin import admin_bp
    from app.routes.user import user_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.api import api_bp

    # Exempt public AJAX predict endpoint from CSRF for interactive live widgets
    csrf.exempt(api_bp)

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(user_bp, url_prefix="/user")
    app.register_blueprint(dashboard_bp, url_prefix="/dashboard")
    app.register_blueprint(api_bp, url_prefix="/api")

    # ── Security Response Headers ─────────────────────────────────────────────
    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self' https: data: 'unsafe-inline' 'unsafe-eval'; "
            "img-src 'self' https: data: blob:; "
            "font-src 'self' https: data: fonts.gstatic.com; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval' https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; "
            "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com;"
        )
        return response

    # ── Root URL Redirection ───────────────────────────────────────────────────
    @app.route("/")
    def index():
        return redirect(url_for("auth.login"))

    # ── Manager Product Routes Alias ──────────────────────────────────────────
    @app.route("/manager/products")
    def manager_products_alias():
        return redirect(url_for("admin.products"))

    @app.route("/manager/products/add", methods=["GET", "POST"])
    def manager_add_product_alias():
        from flask import request
        if request.method == "POST":
            return redirect(url_for("admin.add_product"), code=307)
        return redirect(url_for("admin.add_product"))

    # ── Error Handlers ────────────────────────────────────────────────────────
    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template("errors/403.html", error=error), 403

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template("errors/404.html", error=error), 404

    @app.errorhandler(500)
    def internal_server_error(error):
        app.logger.error(f"[SentimentIQ 500 Handler] Internal Server Error: {error}")
        return render_template("errors/500.html", error=error), 500

    # ── Global Template Context Processors ────────────────────────────────────
    @app.context_processor
    def inject_context():
        return {
            "now": datetime.utcnow(),
            "app_name": "SentimentIQ"
        }

    # ── Database Initialization & Seeding ─────────────────────────────────────
    with app.app_context():
        try:
            db.create_all()
            from sqlalchemy import inspect, text
            inspector = inspect(db.engine)
            if "users" in inspector.get_table_names():
                user_cols = [c["name"] for c in inspector.get_columns("users")]
                if "phone_number" not in user_cols:
                    with db.engine.connect() as conn:
                        conn.execute(text("ALTER TABLE users ADD COLUMN phone_number VARCHAR(20)"))
                        conn.commit()

            if "products" in inspector.get_table_names():
                cols = [c["name"] for c in inspector.get_columns("products")]
                if "product_url" not in cols:
                    with db.engine.connect() as conn:
                        conn.execute(text("ALTER TABLE products ADD COLUMN product_url VARCHAR(500)"))
                        conn.commit()
            _seed_default_data()
        except Exception as exc:
            app.logger.warning(f"Database initialization deferred or connection pending: {exc}")

    return app


def _seed_default_data():
    """
    Idempotent database seeder: inserts default categories and admin/manager accounts
    if they do not already exist.
    """
    from app.models import User, Category
    from werkzeug.security import generate_password_hash

    default_categories = [
        ("Electronics", "Consumer electronic devices and gadgets"),
        ("Mobile Phones", "Smartphones, feature phones, and mobile accessories"),
        ("Laptops", "Portable computing devices, ultrabooks, and accessories"),
        ("Home Appliances", "Kitchen and household domestic appliances"),
        ("Clothing", "Apparel, footwear, and fashion accessories"),
        ("Books", "Physical and digital books across genres"),
        ("Toys & Games", "Children toys, puzzles, and board games"),
        ("Sports", "Sports equipment, activewear, and fitness gear"),
    ]

    for name, desc in default_categories:
        if not Category.query.filter_by(name=name).first():
            db.session.add(Category(name=name, description=desc))

    default_users = [
        ("System Admin", "admin", "9876543210", "admin@sentimentiq.com", "Admin@1234", "admin"),
        ("Demo Manager", "manager", "9876543211", "manager@sentimentiq.com", "Manager@1234", "manager"),
    ]

    for full_name, username, phone, email, pwd, role in default_users:
        u = User.query.filter_by(username=username).first()
        if not u:
            user = User(
                full_name=full_name,
                username=username,
                phone_number=phone,
                email=email,
                password_hash=generate_password_hash(pwd),
                role=role,
                is_active=True
            )
            db.session.add(user)
        else:
            if not u.phone_number:
                u.phone_number = phone

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()

    # Seed sample products and reviews if database is empty
    from app.models import Product, Review
    from app.ml.sentiment_engine import predict_sentiment

    if Product.query.count() == 0:
        admin_user = User.query.filter_by(role="admin").first()
        admin_id = admin_user.id if admin_user else 1

        sample_products = [
            {
                "name": "Apple iPhone 15 Pro",
                "category": "Mobile Phones",
                "brand": "Apple",
                "price": 999.00,
                "description": "Titanium design with A17 Pro chip, customizable Action button, 48MP camera, and USB-C.",
                "reviews": [
                    ("Amazing phone! The battery life easily lasts two full days and the camera is phenomenal.", 5, "Sarah Jenkins"),
                    ("Build quality is unmatched with titanium. Highly recommend upgrading from older models.", 5, "Michael Chang"),
                    ("Good phone overall, but it tends to get warm during fast charging or heavy gaming.", 3, "David Ross"),
                    ("The screen scratches easier than expected and customer service was unhelpful.", 1, "Emily Watson"),
                    ("Terrible overheating issue! Battery drains rapidly within 4 hours. Very disappointed.", 1, "Robert Miller"),
                    ("Average camera improvement compared to last year, nothing groundbreaking for this high price.", 3, "Alex Turner"),
                    ("Super fast processor, smooth 120Hz display, and great audio speakers. Love it!", 5, "Jessica Lee"),
                ]
            },
            {
                "name": "Sony WH-1000XM5 Headphones",
                "category": "Electronics",
                "brand": "Sony",
                "price": 398.00,
                "description": "Industry-leading noise cancellation, crystal clear hands-free calls, up to 30 hours battery life.",
                "reviews": [
                    ("Best active noise cancelling headphones on the market. Sound clarity is breathtaking.", 5, "Daniel Craig"),
                    ("Extremely comfortable for long flights. The battery lasts forever.", 5, "Anna Taylor"),
                    ("Sound quality is good, but the headband feels tighter than the previous XM4 version.", 3, "Brian Scott"),
                    ("Microphone quality during phone calls is muffled and picks up too much background noise.", 2, "Laura White"),
                    ("Earpads started peeling after just 3 months. Poor durability for such expensive headphones.", 1, "Kevin Adams"),
                    ("Decent headphones, but the companion app is confusing and crashes frequently.", 2, "Rachel Green"),
                ]
            },
            {
                "name": "Dell XPS 15 OLED Laptop",
                "category": "Laptops",
                "brand": "Dell",
                "price": 1799.00,
                "description": "15.6 inch 3.5K OLED touchscreen, 13th Gen Intel Core i7, 32GB RAM, 1TB SSD, NVIDIA RTX 4060.",
                "reviews": [
                    ("Stunning OLED display! Perfect laptop for software developers and video editors.", 5, "Chris Evans"),
                    ("Keyboard is tactile and pleasant to type on. Great performance handling multiple virtual machines.", 4, "Sam Wilson"),
                    ("Loud fan noise under moderate load and battery drains in less than 4 hours.", 2, "Peter Parker"),
                    ("Trackpad stopped responding after one week. Technical support took 10 days to resolve.", 1, "Tony Stark"),
                    ("Solid aluminum chassis and snappy performance, though power brick is heavy.", 4, "Natasha Romanoff"),
                ]
            },
            {
                "name": "Samsung Galaxy S24 Ultra",
                "category": "Mobile Phones",
                "brand": "Samsung",
                "price": 1299.99,
                "description": "Titanium exterior, Galaxy AI features, 200MP camera, built-in S Pen, Snapdragon 8 Gen 3.",
                "reviews": [
                    ("The Galaxy AI translation and photo editing tools are magical! Display is bright and flat.", 5, "Bruce Wayne"),
                    ("Battery easily lasts 2 days. The S-Pen is super handy for taking meeting notes.", 5, "Clark Kent"),
                    ("Very heavy in the pocket and sharp corners make it uncomfortable to hold without a case.", 3, "Diana Prince"),
                    ("Camera shutter lag in low light indoors causes blurry photos of pets and kids.", 2, "Barry Allen"),
                    ("Exceptional screen anti-reflective coating! Best screen I have ever used outdoors.", 5, "Arthur Curry"),
                ]
            },
        ]

        for p_info in sample_products:
            cat = Category.query.filter_by(name=p_info["category"]).first()
            if not cat:
                continue
            prod = Product(
                name=p_info["name"],
                category_id=cat.id,
                brand=p_info["brand"],
                price=p_info["price"],
                description=p_info["description"],
                created_by=admin_id
            )
            db.session.add(prod)
            db.session.flush()

            for raw_text, rating, reviewer_name in p_info["reviews"]:
                res = predict_sentiment(raw_text, rating=rating)
                rev = Review(
                    product_id=prod.id,
                    user_id=admin_id,
                    reviewer_name=reviewer_name,
                    reviewer_email=f"{reviewer_name.lower().replace(' ', '.')}@example.com",
                    raw_text=raw_text,
                    cleaned_text=res["cleaned_text"],
                    rating=rating,
                    sentiment_label=res["label"],
                    positive_score=res["positive_score"],
                    negative_score=res["negative_score"],
                    neutral_score=res["neutral_score"],
                    confidence=res["confidence"],
                    source="manual",
                    is_flagged=(res["label"] == "negative"),
                    flag_reason="High negative sentiment detected" if res["label"] == "negative" else None,
                    processed_at=datetime.utcnow()
                )
                db.session.add(rev)

        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
