"""
User routes for browsing products and submitting customer reviews.
"""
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

from app.models import Product
from app.services.reviews import add_review, import_bulk_reviews, get_user_reviews
from app.utils.scraper import scrape_and_analyze_url

user_bp = Blueprint("user", __name__)


@user_bp.route("/")
@login_required
def home():
    """Customer product catalog."""
    products = Product.query.filter_by(is_active=True).order_by(Product.name).all()
    return render_template("user/home.html", products=products)


@user_bp.route("/submit-review", methods=["GET", "POST"])
@login_required
def submit_review():
    """Submit a single review with optional star rating."""
    if current_user.role == "manager":
        products = Product.query.filter_by(is_active=True, created_by=current_user.id).order_by(Product.name).all()
    else:
        products = Product.query.filter_by(is_active=True).order_by(Product.name).all()

    if request.method == "POST":
        product_id = request.form.get("product_id", type=int)
        review_text = request.form.get("review_text", "")
        rating = request.form.get("rating", type=int)
        reviewer_name = request.form.get("reviewer_name", current_user.full_name)

        if not product_id or not review_text.strip():
            flash("Product and review text are required.", "danger")
            return render_template("user/submit_review.html", products=products)

        product = Product.query.get_or_404(product_id)
        if current_user.role == "manager" and product.created_by != current_user.id:
            abort(403, description="Access Denied: You cannot submit reviews to another manager's product.")

        review, result, error = add_review(
            product_id=product_id,
            user_id=current_user.id,
            raw_text=review_text,
            rating=rating,
            reviewer_name=reviewer_name,
            reviewer_email=current_user.email,
            source="manual",
        )

        if error:
            flash(error, "danger")
            return render_template("user/submit_review.html", products=products)

        flash(
            f"Review submitted! Sentiment: {result['label'].capitalize()} "
            f"(Confidence: {result['confidence']:.1f}%)",
            "success",
        )
        return render_template("user/review_result.html", review=review, product=product, result=result)

    return render_template("user/submit_review.html", products=products)


@user_bp.route("/bulk-upload", methods=["GET", "POST"])
@login_required
def bulk_upload():
    """Bulk review upload from CSV or Excel files."""
    if current_user.role == "manager":
        products = Product.query.filter_by(is_active=True, created_by=current_user.id).order_by(Product.name).all()
    else:
        products = Product.query.filter_by(is_active=True).order_by(Product.name).all()

    if request.method == "POST":
        product_id = request.form.get("product_id", type=int)
        file = request.files.get("review_file")

        if not product_id:
            flash("Please select a product.", "danger")
            return render_template("user/bulk_upload.html", products=products)

        product = Product.query.get_or_404(product_id)
        if current_user.role == "manager" and product.created_by != current_user.id:
            abort(403, description="Access Denied: You cannot upload reviews to another manager's product.")

        saved, skipped, error = import_bulk_reviews(
            product_id=product_id,
            user_id=current_user.id,
            user_name=current_user.full_name,
            user_email=current_user.email,
            file_storage=file,
        )

        if error:
            flash(error, "danger")
            return render_template("user/bulk_upload.html", products=products)

        flash(f"Bulk upload complete: {saved} reviews processed, {skipped} skipped.", "success")
        return redirect(url_for("user.my_reviews"))

    return render_template("user/bulk_upload.html", products=products)


@user_bp.route("/my-reviews")
@login_required
def my_reviews():
    """View reviews submitted by current user."""
    page = request.args.get("page", 1, type=int)
    pagination = get_user_reviews(current_user.id, page=page, per_page=15)
    return render_template("user/my_reviews.html", reviews=pagination)


@user_bp.route("/scrape-live-link", methods=["POST"])
@login_required
def scrape_live_link():
    """Analyze reviews from a live Amazon/Flipkart URL."""
    url = request.form.get("live_url", "").strip()
    product_id_raw = request.form.get("product_id")

    if not url:
        flash("Please enter a valid Amazon or Flipkart product URL.", "danger")
        return redirect(url_for("user.submit_review"))

    pid = None
    if product_id_raw and str(product_id_raw).isdigit():
        pid = int(product_id_raw)
        target = Product.query.get(pid)
        if target and current_user.role == "manager" and target.created_by != current_user.id:
            abort(403, description="Access Denied: You cannot attach live reviews to another manager's product.")

    result = scrape_and_analyze_url(url=url, product_id=pid, user_id=current_user.id, max_reviews=25)
    product = result["product"]
    total = result["total_fetched"]
    summary = result["summary"]
    problems = result["problems"]
    source_type = result["source_type"]
    status = result["extraction_status"]

    top_issues = ", ".join([p["aspect"] for p in problems[:3]]) if problems else "None"
    if total == 0:
        flash(
            result.get("error_message") or f"Could not extract reviews for '{product.name}' ({status}).",
            "warning",
        )
    else:
        source_note = "Live Scraped" if source_type == "LIVE_SCRAPED" else f"Demo Fallback ({status})"
        flash(
            f"{source_note}: Analyzed {total} reviews for '{product.name}' "
            f"({summary.get('pos_pct', 0)}% Positive, {summary.get('neg_pct', 0)}% Negative, {summary.get('neu_pct', 0)}% Neutral). "
            f"Top issues: {top_issues}.",
            "success" if source_type == "LIVE_SCRAPED" else "info",
        )

    if current_user.is_manager:
        session["last_scrape"] = {
            "product_id": product.id,
            "product_name": product.name,
            "total_fetched": total,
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

    return redirect(url_for("user.home"))
