"""
Product comparison service.
Compares sentiment health scores and key metrics between two products.
"""
from typing import Dict, Optional, Tuple
from app.models import Product
from app.ml.aspect_detector import detect_problems


def compare_products(
    p1_id: int,
    p2_id: int,
    user=None,
) -> Tuple[Optional[Product], Optional[Product], Optional[Dict], Optional[Dict], Optional[str]]:
    """
    Compare two products head-to-head, respecting tenant scoping for managers.
    """
    if not p1_id or not p2_id:
        return None, None, None, None, "Two product IDs are required for comparison."

    if p1_id == p2_id:
        return None, None, None, None, "Please select two different products to compare."

    prod1 = Product.query.get(p1_id)
    prod2 = Product.query.get(p2_id)

    if not prod1 or not prod2:
        return None, None, None, None, "One or both products could not be found."

    # Multi-tenant isolation: Managers can only compare products they created
    if user and user.role == "manager":
        if prod1.created_by != user.id or prod2.created_by != user.id:
            return None, None, None, None, "Forbidden: You can only compare products created by your account."

    s1 = prod1.sentiment_summary()
    s2 = prod2.sentiment_summary()

    # Extract problem aspects for each product
    neg1 = [r.raw_text for r in prod1.reviews if r.sentiment_label == "negative"]
    neg2 = [r.raw_text for r in prod2.reviews if r.sentiment_label == "negative"]

    cat1 = f"{prod1.category.name if prod1.category else ''} {prod1.name}"
    cat2 = f"{prod2.category.name if prod2.category else ''} {prod2.name}"

    s1["problems"] = detect_problems(neg1, category=cat1, top_n=5)
    s2["problems"] = detect_problems(neg2, category=cat2, top_n=5)

    return prod1, prod2, s1, s2, None

