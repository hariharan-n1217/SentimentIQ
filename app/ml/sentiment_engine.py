"""
ML Sentiment Classification Engine
Module 4: TF-IDF (Word + Character n-grams) + Logistic Regression Inference Engine
Includes Rating-Reinforced Confidence Calibration.
"""
import os
import joblib
import numpy as np
from typing import Dict, List, Optional, Tuple

from app.ml.preprocessor import preprocess

# ── Model artifact paths ───────────────────────────────────────────────────────
_BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
_MODEL_PATH = os.path.join(_BASE_DIR, "sentiment_model.pkl")

# ── Cached pipeline (lazy-loaded) ─────────────────────────────────────────────
_pipeline = None


def _load_pipeline():
    global _pipeline
    if _pipeline is None:
        if os.path.exists(_MODEL_PATH):
            _pipeline = joblib.load(_MODEL_PATH)
        else:
            _pipeline = _build_fallback_pipeline()
    return _pipeline


def reload_model():
    """Force reload the model from disk (call immediately after retraining)."""
    global _pipeline
    _pipeline = None
    return _load_pipeline()


def _build_fallback_pipeline():
    """
    Build and persist a baseline pipeline trained on embedded sample data.
    Called automatically if no serialized model is found on disk.
    """
    from sklearn.pipeline import Pipeline, FeatureUnion
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    texts, labels = _get_sample_data()
    cleaned = [preprocess(t) for t in texts]

    features = FeatureUnion([
        ("word_tfidf", TfidfVectorizer(
            analyzer="word",
            ngram_range=(1, 3),
            max_features=25_000,
            sublinear_tf=True,
            min_df=1,
            strip_accents="unicode"
        )),
        ("char_tfidf", TfidfVectorizer(
            analyzer="char_wb",
            ngram_range=(3, 5),
            max_features=25_000,
            sublinear_tf=True,
            min_df=1,
            strip_accents="unicode"
        )),
    ])

    pipe = Pipeline([
        ("features", features),
        ("clf", LogisticRegression(
            max_iter=2000,
            C=3.0,
            solver="lbfgs",
            class_weight="balanced",
            random_state=42,
        )),
    ])
    pipe.fit(cleaned, labels)
    joblib.dump(pipe, _MODEL_PATH)
    return pipe


# ──────────────────────────────────────────────────────────────────────────────
#  Public Inference API (Routes through the unified 75/25 scoring engine)
# ──────────────────────────────────────────────────────────────────────────────

def predict_sentiment(raw_text: str, rating: Optional[int] = None) -> Dict:
    """
    Predict sentiment for a single review text using the unified 75/25 scoring model.
    """
    from app.services.score import score_review
    return score_review(raw_text, rating=rating)


def predict_batch(raw_texts: List[str], ratings: Optional[List[Optional[int]]] = None) -> List[Dict]:
    """Predict sentiment for a batch of raw texts with optional ratings."""
    from app.services.score import score_batch
    return score_batch(raw_texts, ratings=ratings)


# ─────────────────────────────────────────────────────────────────────────────
#  Embedded sample training data (bootstrapping when no CSV is available)
# ─────────────────────────────────────────────────────────────────────────────

def _get_sample_data() -> Tuple[List[str], List[str]]:
    positive = [
        "This product is absolutely amazing! Best purchase I've made.",
        "Great quality, fast delivery, totally worth the price.",
        "Excellent build quality. Highly recommend to everyone.",
        "I love this product! It works perfectly and looks beautiful.",
        "Outstanding performance, the battery life is fantastic.",
        "Sema phone da! Battery backup vera level ah irukku.",
        "Super ah irukku intha product. Highly recommend panren.",
        "Romba nalla irukku bro. Worth for money device.",
        "Vera level product! Camera quality tharu maru mass.",
        "Worthformoney battrry backup awsm.",
        "Paisa vasool! Best product in this budget range, sema quality.",
        "Ekdum mast product! Packing super and works flawlessly.",
    ] * 15

    negative = [
        "Terrible product. Stopped working after two days.",
        "Very disappointed. The quality is awful and it broke easily.",
        "Worst purchase ever. Complete waste of money.",
        "The battery drains super fast and overheats constantly.",
        "Waste da! Intha phone vaangatheenga, kaasu waste.",
        "Romba worst ah irukku. 2 days la battery dead aayiduchu.",
        "Thalaivali product da ithu. Always lagging and freezing.",
        "Wrost product ever! battrry dead within 3 hours. Disapointed.",
        "Bakwaas product! Ekdum bekar quality and worst customer service.",
        "Complete wasteofmoney! Defective hardware and heating issue.",
    ] * 15

    neutral = [
        "The product is okay. Nothing special but gets the job done.",
        "It is an average product. Works fine for basic tasks.",
        "Average ah irukku intha product. Nothing extraordinary.",
        "Intha price ku paravala da. Basic use ku chalega.",
        "Sumar ah irukku. Camera average, but battery ok ok.",
        "Theek thaak product. Romba perusa onnum illa, chalega.",
        "Fair product. Neither impressed nor disappointed.",
        "Decent product. Camera is average but battery is okay.",
    ] * 20

    texts  = positive + negative + neutral
    labels = (["positive"] * len(positive) +
              ["negative"] * len(negative) +
              ["neutral"]  * len(neutral))
    return texts, labels
