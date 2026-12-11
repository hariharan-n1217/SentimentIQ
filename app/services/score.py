"""
Sentiment scoring service.
Computes sentiment scores using a 75/25 blend of review text and star rating.
"""
from typing import Dict, List, Optional, Tuple
import numpy as np

# Configurable scoring weights and label threshold
TEXT_WEIGHT = 0.75
RATING_WEIGHT = 0.25
SENTIMENT_THRESHOLD = 0.20

# Rating star to linear score mapping (-1.0 to +1.0)
RATING_SCORE_MAP = {
    1: -1.0,
    2: -0.5,
    3:  0.0,
    4:  0.5,
    5:  1.0,
}


def rating_to_score(rating: Optional[int]) -> Optional[float]:
    """Convert a 1-5 star rating to a linear score from -1.0 to +1.0."""
    if rating is None:
        return None
    try:
        r = int(rating)
        return RATING_SCORE_MAP.get(r)
    except (ValueError, TypeError):
        return None


def calculate_sentiment(text_score: float, rating_score: Optional[float], is_short_text: bool = False) -> Tuple[float, str, float]:
    """
    Calculate final composite score, sentiment label, and confidence.
    
    Formula:
        final_score = (text_score * 0.75) + (rating_score * 0.25)
    """
    # Fallback 1: Empty or very short text -> rely on rating with low confidence
    if is_short_text and rating_score is not None:
        final_score = rating_score * 1.0
        confidence = 50.0
    # Fallback 2: No rating provided -> 100% text score
    elif rating_score is None:
        final_score = text_score * 1.0
        confidence = round(min(99.0, max(50.0, abs(final_score) * 100)), 1)
    else:
        # Standard 75/25 blend (words dominate when clashing)
        final_score = (text_score * TEXT_WEIGHT) + (rating_score * RATING_WEIGHT)
        confidence = round(min(99.0, max(50.0, abs(final_score) * 100)), 1)

    # Clamp final score to [-1.0, 1.0]
    final_score = max(-1.0, min(1.0, final_score))

    # Determine label based on threshold
    if final_score > SENTIMENT_THRESHOLD:
        label = "positive"
    elif final_score < -SENTIMENT_THRESHOLD:
        label = "negative"
    else:
        label = "neutral"

    return final_score, label, confidence


def score_review(raw_text: str, rating: Optional[int] = None) -> Dict:
    """
    Score a customer review combining NLP text inference and star rating.
    """
    from app.ml.sentiment_engine import _load_pipeline
    from app.ml.preprocessor import preprocess

    pipeline = _load_pipeline()
    cleaned = preprocess(raw_text or "")
    classes = list(pipeline.classes_)

    is_short = len(cleaned.strip()) < 3
    if is_short:
        # Uniform baseline when text is too short to carry semantic signals
        model_proba = np.array([0.333, 0.334, 0.333])
    else:
        model_proba = pipeline.predict_proba([cleaned])[0]

    class_map = {c: i for i, c in enumerate(classes)}
    idx_neg = class_map.get("negative", 0)
    idx_pos = class_map.get("positive", 2)

    # Derive text score in range [-1.0, +1.0]
    pos_proba = float(model_proba[idx_pos])
    neg_proba = float(model_proba[idx_neg])
    text_score = pos_proba - neg_proba

    r_score = rating_to_score(rating)
    final_score, label, confidence = calculate_sentiment(text_score, r_score, is_short_text=is_short)

    # Calculate calibrated percentage breakdown reflecting the final score
    if final_score > 0:
        pos_pct = round(min(99.0, 50.0 + (final_score * 49.0)), 1)
        neg_pct = round(max(0.5, (1.0 - final_score) * 20.0), 1)
        neu_pct = round(max(0.0, 100.0 - pos_pct - neg_pct), 1)
    elif final_score < 0:
        neg_pct = round(min(99.0, 50.0 + (abs(final_score) * 49.0)), 1)
        pos_pct = round(max(0.5, (1.0 - abs(final_score)) * 20.0), 1)
        neu_pct = round(max(0.0, 100.0 - pos_pct - neg_pct), 1)
    else:
        neu_pct = 70.0
        pos_pct = 15.0
        neg_pct = 15.0

    return {
        "label": label,
        "positive_score": pos_pct,
        "negative_score": neg_pct,
        "neutral_score": neu_pct,
        "confidence": confidence,
        "cleaned_text": cleaned,
        "composite_score": round(final_score, 4),
    }


def score_batch(raw_texts: List[str], ratings: Optional[List[Optional[int]]] = None) -> List[Dict]:
    """Score a batch of customer reviews."""
    if ratings is None:
        ratings = [None] * len(raw_texts)
    return [score_review(text, rating=r) for text, r in zip(raw_texts, ratings)]


# Direct aliases for backward compatibility
predict_sentiment = score_review
predict_batch = score_batch

