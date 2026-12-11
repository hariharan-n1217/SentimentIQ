"""
Dashboard routes for manager analytics, product comparison, problem diagnosis, and report exports.
"""
import os
from datetime import datetime
from functools import wraps

from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    send_file,
    jsonify,
    current_app,
    session,
    abort,
)
from flask_login import login_required, current_user

from app import db
from app.models import Product, Review, Report
from app.ml.aspect_detector import detect_problems
from app.services.compare import compare_products
from app.services.reports import export_pdf, export_csv

dashboard_bp = Blueprint("dashboard", __name__)

NEGATIVE_ALERT_THRESHOLD = 35.0


def manager_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.is_manager:
            flash("Manager access required.", "danger")
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return decorated


@dashboard_bp.route("/")
@login_required
@manager_required
def index():
    """Main analytical dashboard displaying metrics, problem aspects, and recent customer reviews."""
    if current_user.role == "manager":
        products = Product.query.filter_by(is_active=True, created_by=current_user.id).order_by(Product.name).all()
        mgr_pids = [p.id for p in products]
        global_stats = {
            "total_reviews": Review.query.filter(Review.product_id.in_(mgr_pids)).count() if mgr_pids else 0,
            "total_products": len(products),
            "positive": Review.query.filter(Review.product_id.in_(mgr_pids), Review.sentiment_label == "positive").count() if mgr_pids else 0,
            "negative": Review.query.filter(Review.product_id.in_(mgr_pids), Review.sentiment_label == "negative").count() if mgr_pids else 0,
            "neutral": Review.query.filter(Review.product_id.in_(mgr_pids), Review.sentiment_label == "neutral").count() if mgr_pids else 0,
        }
        critical = (
            Review.query.filter(Review.product_id.in_(mgr_pids), Review.sentiment_label == "negative", Review.is_flagged == True)
            .order_by(Review.created_at.desc())
            .limit(5)
            .all()
        ) if mgr_pids else []
    else:
        products = Product.query.filter_by(is_active=True).order_by(Product.name).all()
        global_stats = {
            "total_reviews": Review.query.count(),
            "total_products": Product.query.count(),
            "positive": Review.query.filter_by(sentiment_label="positive").count(),
            "negative": Review.query.filter_by(sentiment_label="negative").count(),
            "neutral": Review.query.filter_by(sentiment_label="neutral").count(),
        }
        critical = (
            Review.query.filter_by(sentiment_label="negative", is_flagged=True)
            .order_by(Review.created_at.desc())
            .limit(5)
            .all()
        )

    selected_id = request.args.get("product_id", type=int)
    product = None
    summary = {}
    problems = []
    reviews = []
    alert = False

    if not selected_id and products:
        product = products[0]
        selected_id = product.id

    if selected_id and not product:
        product = Product.query.get(selected_id)

    if product:
        if current_user.role == "manager" and product.created_by != current_user.id:
            abort(403, description="Access Denied: You cannot view metrics for another manager's product.")
        summary = product.sentiment_summary()
        reviews = product.reviews
        neg_texts = [r.raw_text for r in reviews if r.sentiment_label == "negative"]
        cat_name = f"{product.category.name if product.category else ''} {product.name}"
        problems = detect_problems(neg_texts, category=cat_name, top_n=6)
        alert = summary.get("neg_pct", 0) > NEGATIVE_ALERT_THRESHOLD

    last_scrape = session.pop("last_scrape", None)

    return render_template(
        "dashboard/index.html",
        products=products,
        selected_product=product,
        summary=summary,
        problems=problems,
        reviews=reviews[:20],
        alert=alert,
        global_stats=global_stats,
        critical=critical,
        last_scrape=last_scrape,
    )


@dashboard_bp.route("/compare")
@login_required
@manager_required
def compare():
    """Compare two products head-to-head."""
    if current_user.role == "manager":
        products = Product.query.filter_by(is_active=True, created_by=current_user.id).order_by(Product.name).all()
    else:
        products = Product.query.filter_by(is_active=True).order_by(Product.name).all()

    pid1 = request.args.get("p1", type=int)
    pid2 = request.args.get("p2", type=int)

    p1, p2, s1, s2, _ = compare_products(pid1, pid2, user=current_user)

    return render_template(
        "dashboard/compare.html",
        products=products,
        p1=p1,
        p2=p2,
        s1=s1,
        s2=s2,
    )


@dashboard_bp.route("/report/<int:product_id>/<report_type>")
@login_required
@manager_required
def generate_report(product_id, report_type):
    """Generate and download a PDF or CSV report for a product."""
    product = Product.query.get_or_404(product_id)
    if current_user.role == "manager" and product.created_by != current_user.id:
        abort(403, description="Access Denied: You cannot export reports for another manager's product.")

    summary = product.sentiment_summary()
    reviews = product.reviews

    neg_texts = [r.raw_text for r in reviews if r.sentiment_label == "negative"]
    cat_name = f"{product.category.name if product.category else ''} {product.name}"
    problems = detect_problems(neg_texts, category=cat_name, top_n=6)

    reports_dir = os.path.join(current_app.root_path, "static", "reports")
    os.makedirs(reports_dir, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    reviews_data = [
        {
            "id": r.id,
            "reviewer_name": r.reviewer_name,
            "raw_text": r.raw_text,
            "sentiment_label": r.sentiment_label,
            "positive_score": r.positive_score,
            "negative_score": r.negative_score,
            "neutral_score": r.neutral_score,
            "confidence": r.confidence,
            "rating": r.rating,
            "source": r.source,
            "created_at": str(r.created_at),
        }
        for r in reviews
    ]

    if report_type == "pdf":
        fname = f"report_{product_id}_{ts}.pdf"
        fpath = os.path.join(reports_dir, fname)
        export_pdf(product.name, summary, problems, reviews_data, fpath)
        mime = "application/pdf"
    elif report_type == "csv":
        fname = f"report_{product_id}_{ts}.csv"
        fpath = os.path.join(reports_dir, fname)
        export_csv(product.name, reviews_data, fpath)
        mime = "text/csv"
    else:
        flash("Invalid report format requested.", "danger")
        return redirect(url_for("dashboard.index", product_id=product_id))

    rel_path = os.path.join("static", "reports", fname)
    rpt = Report(
        product_id=product_id,
        generated_by=current_user.id,
        report_type=report_type,
        file_path=rel_path,
    )
    db.session.add(rpt)
    db.session.commit()

    return send_file(fpath, mimetype=mime, as_attachment=True, download_name=fname)


@dashboard_bp.route("/flag-review/<int:rid>", methods=["POST"])
@login_required
@manager_required
def flag_review(rid):
    """Toggle flagged status for a review."""
    review = Review.query.get_or_404(rid)
    if current_user.role == "manager" and review.product.created_by != current_user.id:
        abort(403, description="Access Denied: You cannot moderate reviews for another manager's product.")

    review.is_flagged = not review.is_flagged
    review.flag_reason = request.form.get("reason", "Manually flagged")
    db.session.commit()
    state = "flagged" if review.is_flagged else "unflagged"
    return jsonify({"status": "ok", "flagged": review.is_flagged, "message": f"Review {state}."})


@dashboard_bp.route("/scrape-live-link", methods=["POST"])
@login_required
@manager_required
def scrape_live_link():
    """Trigger live review scraping from dashboard."""
    from app.routes.admin import scrape_live_link as admin_scrape
    return admin_scrape()


@dashboard_bp.route("/products/<int:pid>/sync-reviews", methods=["POST"])
@login_required
@manager_required
def sync_reviews(pid):
    """Sync live reviews for a product."""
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
