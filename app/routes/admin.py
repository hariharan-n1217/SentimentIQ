"""
Admin and manager routes for product management, user administration, and system stats.
"""
from functools import wraps

from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    session,
    abort,
)
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash

from app import db
from app.models import User, Product, Category, Review
from app.services.products import (
    list_products,
    create_product,
    update_product,
    delete_product,
)

admin_bp = Blueprint("admin", __name__)


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or current_user.role != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated


def admin_or_manager_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_manager:
            flash("Admin or Manager access required.", "danger")
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated


# ── System Dashboard (Admin) ──────────────────────────────────────────────────
@admin_bp.route("/")
@admin_bp.route("/dashboard")
@login_required
@admin_required
def dashboard():
    stats = {
        "total_users": User.query.count(),
        "total_products": Product.query.count(),
        "total_reviews": Review.query.count(),
        "positive": Review.query.filter_by(sentiment_label="positive").count(),
        "negative": Review.query.filter_by(sentiment_label="negative").count(),
        "neutral": Review.query.filter_by(sentiment_label="neutral").count(),
    }
    recent_reviews = Review.query.order_by(Review.created_at.desc()).limit(10).all()
    recent_users = User.query.order_by(User.created_at.desc()).limit(5).all()
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        recent_reviews=recent_reviews,
        recent_users=recent_users,
    )


# ── Products Management ───────────────────────────────────────────────────────
@admin_bp.route("/products")
@login_required
@admin_or_manager_required
def products():
    page = request.args.get("page", 1, type=int)
    search = request.args.get("q", "").strip()
    cat_id = request.args.get("cat", type=int)

    pagination = list_products(
        user=current_user,
        search=search,
        category_id=cat_id,
        page=page,
        per_page=12,
    )
    categories = Category.query.order_by(Category.name).all()
    return render_template(
        "admin/products.html",
        products=pagination,
        categories=categories,
        search=search,
        cat_id=cat_id,
    )


@admin_bp.route("/products/add", methods=["GET", "POST"])
@login_required
@admin_or_manager_required
def add_product():
    categories = Category.query.order_by(Category.name).all()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category_id = request.form.get("category_id", type=int)
        description = request.form.get("description", "").strip()
        brand = request.form.get("brand", "").strip()
        price = request.form.get("price", type=float)
        product_url = request.form.get("product_url", "").strip()
        image_file = request.files.get("image")

        product, error = create_product(
            name=name,
            category_id=category_id,
            creator_id=current_user.id,
            description=description,
            brand=brand,
            price=price,
            product_url=product_url,
            image_file=image_file,
        )

        if error:
            flash(error, "danger")
            return render_template("admin/add_product.html", categories=categories)

        # If product URL is provided, automatically trigger review sync
        if product_url:
            from app.utils.scraper import fetch_ecommerce_reviews, ingest_scraped_reviews
            reviews_data = fetch_ecommerce_reviews(url=product_url, product_name=product.name, max_reviews=25)
            saved, _ = ingest_scraped_reviews(product.id, current_user.id, reviews_data)
            flash(f'Product "{name}" added and synced with {saved} live reviews!', "success")
        else:
            flash(f'Product "{name}" added successfully!', "success")

        return redirect(url_for("admin.products"))

    return render_template("admin/add_product.html", categories=categories)


@admin_bp.route("/products/edit/<int:pid>", methods=["GET", "POST"])
@login_required
@admin_or_manager_required
def edit_product(pid):
    product = Product.query.get_or_404(pid)
    if current_user.role == "manager" and product.created_by != current_user.id:
        abort(403, description="Access Denied: You cannot edit another manager's product.")

    categories = Category.query.order_by(Category.name).all()

    if request.method == "POST":
        update_product(
            product=product,
            name=request.form.get("name", product.name).strip(),
            category_id=request.form.get("category_id", product.category_id, type=int),
            description=request.form.get("description", "").strip(),
            brand=request.form.get("brand", "").strip(),
            price=request.form.get("price", type=float),
            product_url=request.form.get("product_url", "").strip(),
            is_active=bool(request.form.get("is_active")),
            image_file=request.files.get("image"),
        )
        flash("Product updated successfully.", "success")
        return redirect(url_for("admin.products"))

    return render_template("admin/edit_product.html", product=product, categories=categories)


@admin_bp.route("/products/sync-reviews/<int:pid>", methods=["POST"])
@login_required
@admin_or_manager_required
def sync_live_reviews(pid):
    product = Product.query.get_or_404(pid)
    if current_user.role == "manager" and product.created_by != current_user.id:
        abort(403, description="Access Denied: You cannot sync reviews for another manager's product.")

    from app.utils.scraper import fetch_ecommerce_reviews, ingest_scraped_reviews
    target_url = product.product_url or f"https://www.amazon.in/dp/mock-{product.id}"
    reviews_data = fetch_ecommerce_reviews(url=target_url, product_name=product.name, max_reviews=25)
    saved, skipped = ingest_scraped_reviews(product.id, current_user.id, reviews_data)

    if saved > 0:
        flash(f"Successfully fetched & synced {saved} live reviews for '{product.name}'!", "success")
    else:
        flash(f"Live reviews for '{product.name}' are already up to date ({skipped} verified).", "info")

    next_url = request.referrer or url_for("dashboard.index", product_id=product.id)
    return redirect(next_url)


@admin_bp.route("/products/delete/<int:pid>", methods=["POST"])
@login_required
@admin_or_manager_required
def delete_product_route(pid):
    product = Product.query.get_or_404(pid)
    if current_user.role == "manager" and product.created_by != current_user.id:
        abort(403, description="Access Denied: You cannot delete another manager's product.")

    delete_product(product)
    flash("Product deleted.", "info")
    return redirect(url_for("admin.products"))


# ── User Administration ───────────────────────────────────────────────────────
@admin_bp.route("/users")
@login_required
@admin_required
def users():
    all_users = User.query.order_by(User.created_at.desc()).all()
    return render_template("admin/users.html", users=all_users)


@admin_bp.route("/users/toggle/<int:uid>", methods=["POST"])
@login_required
@admin_required
def toggle_user(uid):
    user = User.query.get_or_404(uid)
    if user.id == current_user.id:
        flash("Cannot deactivate your own account.", "warning")
    else:
        user.is_active = not user.is_active
        db.session.commit()
        state = "activated" if user.is_active else "deactivated"
        flash(f"User {user.username} has been {state}.", "info")
    return redirect(url_for("admin.users"))


@admin_bp.route("/users/reset/<int:uid>", methods=["POST"])
@login_required
@admin_required
def reset_password(uid):
    user = User.query.get_or_404(uid)
    new_pwd = request.form.get("new_password", "").strip()
    if len(new_pwd) < 8:
        flash("Password must be at least 8 characters.", "danger")
    else:
        user.password_hash = generate_password_hash(new_pwd)
        db.session.commit()
        flash(f"Password reset for {user.username}.", "success")
    return redirect(url_for("admin.users"))


# ── Review Overview ───────────────────────────────────────────────────────────
@admin_bp.route("/reviews")
@login_required
@admin_required
def reviews():
    page = request.args.get("page", 1, type=int)
    sentiment = request.args.get("sentiment", "")
    query = Review.query
    if sentiment in ("positive", "negative", "neutral"):
        query = query.filter_by(sentiment_label=sentiment)
    pagination = query.order_by(Review.created_at.desc()).paginate(page=page, per_page=20)
    return render_template("admin/reviews.html", reviews=pagination, sentiment=sentiment)


@admin_bp.route("/scrape-live-link", methods=["POST"])
@login_required
@admin_or_manager_required
def scrape_live_link():
    url = request.form.get("live_url", "").strip()
    product_id_raw = request.form.get("product_id")

    if not url:
        flash("Please enter a valid Amazon or Flipkart product URL.", "danger")
        return redirect(url_for("admin.products"))

    pid = None
    if product_id_raw and str(product_id_raw).isdigit():
        pid = int(product_id_raw)
        target = Product.query.get(pid)
        if target and current_user.role == "manager" and target.created_by != current_user.id:
            abort(403, description="Access Denied: You cannot attach live reviews to another manager's product.")

    from app.utils.scraper import scrape_and_analyze_url
    result = scrape_and_analyze_url(url=url, product_id=pid, user_id=current_user.id, max_reviews=25)

    product = result["product"]
    summary = result["summary"]
    problems = result["problems"]
    source_type = result["source_type"]
    status = result["extraction_status"]

    top_issues = ", ".join([p["aspect"] for p in problems[:3]]) if problems else "None"
    if result["total_fetched"] == 0:
        flash(
            result.get("error_message") or f"Could not extract reviews for '{product.name}' ({status}).",
            "warning",
        )
    else:
        source_note = "Live Scraped" if source_type == "LIVE_SCRAPED" else f"Demo Fallback ({status})"
        flash(
            f"{source_note}: Analyzed {result['total_fetched']} reviews for '{product.name}' "
            f"({summary.get('pos_pct', 0)}% Positive, {summary.get('neg_pct', 0)}% Negative, {summary.get('neu_pct', 0)}% Neutral). "
            f"Top issues: {top_issues}.",
            "success" if source_type == "LIVE_SCRAPED" else "info",
        )

    session["last_scrape"] = {
        "product_id": product.id,
        "product_name": product.name,
        "total_fetched": result["total_fetched"],
        "saved_count": result["saved_count"],
        "pos_pct": summary.get("pos_pct", 0),
        "neg_pct": summary.get("neg_pct", 0),
        "neu_pct": summary.get("neu_pct", 0),
        "problems": problems,
        "url": result["resolved_url"] or url,
        "total_ratings": result["total_ratings"],
        "total_ratings_display": result["total_ratings_display"],
        "source_type": source_type,
        "extraction_status": status,
        "error_message": result["error_message"],
    }

    return redirect(url_for("dashboard.index", product_id=product.id))
