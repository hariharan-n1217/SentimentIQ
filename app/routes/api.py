"""
JSON API routes for AJAX requests from the web client.
"""
from flask import Blueprint, jsonify, request
from flask_login import login_required, current_user

from app.models import Product
from app.services.score import score_review
from app.services.compare import compare_products as compare_service
from app.ml.aspect_detector import detect_problems

api_bp = Blueprint("api", __name__)


@api_bp.route("/predict", methods=["POST"])
@login_required
def predict():
    """Predict sentiment for customer review text with optional rating."""
    data = request.get_json(silent=True) or {}
    text = data.get("text", "").strip()
    if not text:
        return jsonify({"error": "text is required"}), 400

    rating = data.get("rating")
    if rating is not None:
        try:
            rating = int(rating)
        except (ValueError, TypeError):
            rating = None

    result = score_review(text, rating=rating)
    return jsonify(result)


@api_bp.route("/product/<int:pid>/stats")
@login_required
def product_stats(pid):
    """Return JSON sentiment metrics and timeline trend for charts."""
    product = Product.query.get_or_404(pid)
    if current_user.role == "manager" and product.created_by != current_user.id:
        return jsonify({"error": "Forbidden: Tenant isolation restricts access."}), 403

    summary = product.sentiment_summary()

    trend = {}
    for r in product.reviews:
        if r.created_at:
            d = r.created_at.strftime("%Y-%m-%d")
            if d not in trend:
                trend[d] = {"positive": 0, "negative": 0, "neutral": 0}
            lbl = r.sentiment_label or "neutral"
            if lbl in trend[d]:
                trend[d][lbl] += 1
            else:
                trend[d][lbl] = 1

    dates = sorted(trend.keys())

    return jsonify({
        "summary": summary,
        "trend_dates": dates,
        "trend_data": trend,
    })


@api_bp.route("/product/<int:pid>/problems")
@login_required
def product_problems(pid):
    """Return recurring problem aspects detected in negative reviews."""
    product = Product.query.get_or_404(pid)
    if current_user.role == "manager" and product.created_by != current_user.id:
        return jsonify({"error": "Forbidden: Tenant isolation restricts access."}), 403

    neg_texts = [r.raw_text for r in product.reviews if r.sentiment_label == "negative"]
    cat_name = f"{product.category.name if product.category else ''} {product.name}"
    problems = detect_problems(neg_texts, category=cat_name, top_n=8)

    return jsonify({"problems": problems, "neg_count": len(neg_texts)})


@api_bp.route("/compare/<int:p1>/<int:p2>")
@login_required
def compare_products_route(p1, p2):
    """Return comparison JSON payload for two products."""
    prod1, prod2, s1, s2, error = compare_service(p1, p2, user=current_user)
    if error:
        status_code = 403 if "Forbidden" in error else 400
        return jsonify({"error": error}), status_code

    return jsonify({
        "product1": {"id": prod1.id, "name": prod1.name, **s1},
        "product2": {"id": prod2.id, "name": prod2.name, **s2},
    })
