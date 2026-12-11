"""
Review ingestion and query service.
Handles manual review submissions, file parsing, and bulk uploads.
"""
import os
import uuid
from datetime import datetime
from typing import Dict, List, Optional, Tuple
import bleach
import pandas as pd
from flask import current_app
from werkzeug.datastructures import FileStorage

from app import db
from app.models import Review, Product
from app.services.score import score_review, score_batch
from app.utils.email_alerts import check_and_trigger_manager_alert

ALLOWED_EXTENSIONS = {"csv", "xlsx", "xls"}


def is_allowed_upload(filename: str) -> bool:
    """Check if uploaded file has a valid data extension."""
    return "." in filename and filename.rsplit(".", 1)[-1].lower() in ALLOWED_EXTENSIONS


def add_review(
    product_id: int,
    user_id: int,
    raw_text: str,
    rating: Optional[int] = None,
    reviewer_name: str = "Anonymous",
    reviewer_email: Optional[str] = None,
    source: str = "manual",
) -> Tuple[Optional[Review], Optional[Dict], Optional[str]]:
    """Sanitize, score, and persist a single customer review."""
    safe_text = bleach.clean(raw_text.strip(), tags=[], strip=True)
    if not safe_text:
        return None, None, "Review text cannot be empty."

    safe_name = bleach.clean(reviewer_name.strip() if reviewer_name else "Anonymous", tags=[], strip=True)

    # Valid rating range is 1 to 5
    clean_rating = int(rating) if rating and 1 <= int(rating) <= 5 else None

    # Score using the unified 75/25 sentiment model
    result = score_review(safe_text, rating=clean_rating)

    review = Review(
        product_id=product_id,
        user_id=user_id,
        reviewer_name=safe_name,
        reviewer_email=reviewer_email,
        raw_text=safe_text,
        cleaned_text=result["cleaned_text"],
        rating=clean_rating,
        sentiment_label=result["label"],
        positive_score=result["positive_score"],
        negative_score=result["negative_score"],
        neutral_score=result["neutral_score"],
        confidence=result["confidence"],
        source=source,
        is_flagged=(result["label"] == "negative"),
        flag_reason="Critical negative review detected" if result["label"] == "negative" else None,
        processed_at=datetime.utcnow(),
    )
    db.session.add(review)
    db.session.commit()

    # Trigger async notification if threshold is reached
    check_and_trigger_manager_alert(product_id)

    return review, result, None


def import_bulk_reviews(
    product_id: int,
    user_id: int,
    user_name: str,
    user_email: str,
    file_storage: FileStorage,
) -> Tuple[int, int, Optional[str]]:
    """Parse CSV or Excel file and ingest reviews in bulk."""
    if not file_storage or not is_allowed_upload(file_storage.filename):
        return 0, 0, "Invalid file format. Please upload a CSV or Excel file."

    ext = file_storage.filename.rsplit(".", 1)[-1].lower()
    temp_filename = f"{uuid.uuid4().hex}.{ext}"
    temp_path = os.path.join(current_app.config["UPLOAD_FOLDER"], temp_filename)
    file_storage.save(temp_path)

    try:
        if ext == "csv":
            df = pd.read_csv(temp_path, encoding="utf-8-sig")
        else:
            df = pd.read_excel(temp_path)
    except Exception as e:
        return 0, 0, f"Failed to read file: {e}"
    finally:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass

    # Detect text, rating, and reviewer name columns
    col_map = {}
    for col in df.columns:
        lc = str(col).strip().lower()
        if lc in ("text", "review", "review_text", "comment", "feedback"):
            col_map["text"] = col
        elif lc in ("rating", "score", "stars"):
            col_map["rating"] = col
        elif lc in ("name", "reviewer", "customer", "reviewer_name"):
            col_map["name"] = col

    if "text" not in col_map:
        return 0, 0, "File must contain a column named 'text', 'review', or 'comment'."

    df = df.dropna(subset=[col_map["text"]])
    raw_texts = df[col_map["text"]].astype(str).tolist()

    # Parse optional ratings
    ratings_list = []
    if "rating" in col_map:
        for val in df[col_map["rating"]]:
            try:
                r = int(val)
                ratings_list.append(r if 1 <= r <= 5 else None)
            except Exception:
                ratings_list.append(None)
    else:
        ratings_list = [None] * len(raw_texts)

    # Score using the unified 75/25 batch inference
    results = score_batch(raw_texts, ratings=ratings_list)
    batch_id = uuid.uuid4().hex
    saved = 0
    skipped = 0

    for i, (text, rating, result) in enumerate(zip(raw_texts, ratings_list, results)):
        if len(text.strip()) < 3:
            skipped += 1
            continue

        reviewer = user_name
        if "name" in col_map:
            try:
                name_val = str(df.iloc[i][col_map["name"]]).strip()
                if name_val:
                    reviewer = name_val
            except Exception:
                pass

        safe_text = bleach.clean(text.strip(), tags=[], strip=True)
        safe_reviewer = bleach.clean(reviewer, tags=[], strip=True)

        rev = Review(
            product_id=product_id,
            user_id=user_id,
            reviewer_name=safe_reviewer,
            reviewer_email=user_email,
            raw_text=safe_text,
            cleaned_text=result["cleaned_text"],
            rating=rating,
            sentiment_label=result["label"],
            positive_score=result["positive_score"],
            negative_score=result["negative_score"],
            neutral_score=result["neutral_score"],
            confidence=result["confidence"],
            source="csv" if ext == "csv" else "excel",
            batch_id=batch_id,
            is_flagged=(result["label"] == "negative"),
            flag_reason="Bulk import negative review" if result["label"] == "negative" else None,
            processed_at=datetime.utcnow(),
        )
        db.session.add(rev)
        saved += 1

    db.session.commit()
    check_and_trigger_manager_alert(product_id)

    return saved, skipped, None


def get_user_reviews(user_id: int, page: int = 1, per_page: int = 15):
    """Fetch paginated reviews submitted by a specific user."""
    return (
        Review.query.filter_by(user_id=user_id)
        .order_by(Review.created_at.desc())
        .paginate(page=page, per_page=per_page)
    )

