"""
SentimentIQ - Text Sentiment Analysis System
SQLAlchemy ORM Database Models (Matching schema.sql)
"""
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


class User(db.Model, UserMixin):
    """
    Users table: system administrators, managers, and registered customers/users.
    """
    __tablename__ = "users"

    id            = db.Column(db.Integer, primary_key=True, autoincrement=True)
    full_name     = db.Column(db.String(150), nullable=False)
    username      = db.Column(db.String(80), nullable=False, unique=True, index=True)
    phone_number  = db.Column(db.String(20), nullable=True, unique=True, index=True)
    email         = db.Column(db.String(120), nullable=True, unique=True, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role          = db.Column(db.Enum("admin", "manager", "user", name="user_roles"), nullable=False, default="user", index=True)
    is_active     = db.Column(db.Boolean, nullable=False, default=True)
    created_at    = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    last_login    = db.Column(db.DateTime, nullable=True)
    avatar        = db.Column(db.String(255), nullable=True)

    # Relationships
    products = db.relationship("Product", back_populates="creator", foreign_keys="Product.created_by")
    reviews  = db.relationship("Review", back_populates="reviewer", foreign_keys="Review.user_id")
    reports  = db.relationship("Report", back_populates="generator", cascade="all, delete-orphan")

    def set_password(self, password: str):
        """Hashes and stores the user's password."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        """Verifies given password against stored hash."""
        return check_password_hash(self.password_hash, password)

    @property
    def is_admin(self) -> bool:
        return self.role == "admin"

    @property
    def is_manager(self) -> bool:
        return self.role in ("admin", "manager")

    def get_avatar_url(self) -> str:
        """Returns local uploaded avatar or a generated UI-Avatars URL."""
        if self.avatar:
            return f"/static/uploads/{self.avatar}"
        name_param = self.full_name.replace(" ", "+") if self.full_name else "User"
        return f"https://ui-avatars.com/api/?name={name_param}&background=dc143c&color=fff&size=128"

    def __repr__(self):
        return f"<User id={self.id} username='{self.username}' role='{self.role}'>"


class Category(db.Model):
    """
    Categories table: product classifications (e.g., Electronics, Laptops, Mobile Phones).
    """
    __tablename__ = "categories"

    id          = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name        = db.Column(db.String(100), nullable=False, unique=True)
    description = db.Column(db.Text, nullable=True)
    created_at  = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # Relationships
    products = db.relationship("Product", back_populates="category", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Category id={self.id} name='{self.name}'>"


class Product(db.Model):
    """
    Products table: items being analyzed for reviews and customer sentiment.
    """
    __tablename__ = "products"

    id          = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name        = db.Column(db.String(200), nullable=False, index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True)
    description = db.Column(db.Text, nullable=True)
    image_url   = db.Column(db.String(500), nullable=True)
    product_url = db.Column(db.String(500), nullable=True)
    brand       = db.Column(db.String(100), nullable=True)
    price       = db.Column(db.Numeric(10, 2), nullable=True)
    created_by  = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    is_active   = db.Column(db.Boolean, nullable=False, default=True)
    created_at  = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at  = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    category = db.relationship("Category", back_populates="products")
    creator  = db.relationship("User", back_populates="products", foreign_keys=[created_by])
    reviews  = db.relationship("Review", back_populates="product", cascade="all, delete-orphan")
    aspects  = db.relationship("AspectKeyword", back_populates="product", cascade="all, delete-orphan")

    def get_image_url(self) -> str:
        """Returns product image url or placeholder fallback."""
        if self.image_url:
            if self.image_url.startswith("http://") or self.image_url.startswith("https://"):
                return self.image_url
            return f"/static/uploads/{self.image_url}"
        return "/static/images/product_placeholder.png"

    def sentiment_summary(self) -> dict:
        """Calculates aggregated sentiment counts, percentages, average star rating, and Net Sentiment Health Score."""
        total = len(self.reviews)
        if total == 0:
            return {
                "total": 0,
                "positive": 0,
                "negative": 0,
                "neutral": 0,
                "pos_pct": 0.0,
                "neg_pct": 0.0,
                "neu_pct": 0.0,
                "avg_rating": 0.0,
                "health_score": 0.0,
            }

        pos = sum(1 for r in self.reviews if r.sentiment_label == "positive")
        neg = sum(1 for r in self.reviews if r.sentiment_label == "negative")
        neu = sum(1 for r in self.reviews if r.sentiment_label == "neutral")
        ratings = [r.rating for r in self.reviews if r.rating is not None]
        avg_rating = round(sum(ratings) / len(ratings), 1) if ratings else 0.0
        health_score = round(((pos * 100) + (neu * 50)) / total, 1)

        return {
            "total": total,
            "positive": pos,
            "negative": neg,
            "neutral": neu,
            "pos_pct": round((pos / total) * 100, 1),
            "neg_pct": round((neg / total) * 100, 1),
            "neu_pct": round((neu / total) * 100, 1),
            "avg_rating": avg_rating,
            "health_score": health_score,
        }

    def __repr__(self):
        return f"<Product id={self.id} name='{self.name}'>"


class Review(db.Model):
    """
    Reviews table: individual customer reviews with ML sentiment scores, confidence, and aspect tags.
    """
    __tablename__ = "reviews"

    id              = db.Column(db.Integer, primary_key=True, autoincrement=True)
    product_id      = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id         = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reviewer_name   = db.Column(db.String(150), nullable=True)
    reviewer_email  = db.Column(db.String(120), nullable=True)
    raw_text        = db.Column(db.Text, nullable=False)
    cleaned_text    = db.Column(db.Text, nullable=True)
    rating          = db.Column(db.SmallInteger, nullable=True)
    sentiment_label = db.Column(db.Enum("positive", "negative", "neutral", name="sentiment_labels"), nullable=True, index=True)
    positive_score  = db.Column(db.Float, nullable=True)
    negative_score  = db.Column(db.Float, nullable=True)
    neutral_score   = db.Column(db.Float, nullable=True)
    confidence      = db.Column(db.Float, nullable=True)
    source          = db.Column(db.Enum("manual", "csv", "excel", "api", "scraper", "live_link", name="review_sources"), nullable=False, default="manual")
    batch_id        = db.Column(db.String(64), nullable=True, index=True)
    is_flagged      = db.Column(db.Boolean, nullable=False, default=False, index=True)
    flag_reason     = db.Column(db.String(255), nullable=True)
    created_at      = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)
    processed_at    = db.Column(db.DateTime, nullable=True)

    # Relationships
    product  = db.relationship("Product", back_populates="reviews")
    reviewer = db.relationship("User", back_populates="reviews", foreign_keys=[user_id])

    def sentiment_badge_class(self) -> str:
        """CSS class helper for rendering sentiment badges in templates."""
        badges = {
            "positive": "badge-positive",
            "negative": "badge-negative",
            "neutral": "badge-neutral",
        }
        return badges.get(self.sentiment_label, "badge-neutral")

    def __repr__(self):
        return f"<Review id={self.id} product_id={self.product_id} label='{self.sentiment_label}'>"


class AspectKeyword(db.Model):
    """
    Aspect Keywords table: mined problem terms and topics associated with products (Problem Detector).
    """
    __tablename__ = "aspect_keywords"

    id         = db.Column(db.Integer, primary_key=True, autoincrement=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="CASCADE"), nullable=False, index=True)
    aspect     = db.Column(db.String(100), nullable=False)
    keyword    = db.Column(db.String(100), nullable=False)
    frequency  = db.Column(db.Integer, nullable=False, default=1)
    last_seen  = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    product = db.relationship("Product", back_populates="aspects")

    __table_args__ = (
        db.UniqueConstraint("product_id", "aspect", "keyword", name="uq_aspect_keyword"),
    )

    def __repr__(self):
        return f"<AspectKeyword id={self.id} aspect='{self.aspect}' keyword='{self.keyword}' freq={self.frequency}>"


class Report(db.Model):
    """
    Reports table: tracks generated analytical reports (PDF, CSV, Excel) for audits and downloads.
    """
    __tablename__ = "reports"

    id           = db.Column(db.Integer, primary_key=True, autoincrement=True)
    product_id   = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    generated_by = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    report_type  = db.Column(db.Enum("pdf", "csv", "excel", name="report_types"), nullable=False, default="pdf")
    file_path    = db.Column(db.String(500), nullable=False)
    parameters   = db.Column(db.JSON, nullable=True)
    created_at   = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    # Relationships
    product   = db.relationship("Product", foreign_keys=[product_id])
    generator = db.relationship("User", back_populates="reports")

    def __repr__(self):
        return f"<Report id={self.id} type='{self.report_type}' file='{self.file_path}'>"
