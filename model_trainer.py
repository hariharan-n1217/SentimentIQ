"""
model_trainer.py
─────────────────────────────────────────────────────────────────
Standalone script to train (or retrain) the SentimentIQ ML pipeline.
Run from the project root:
    python model_trainer.py
    python model_trainer.py --csv data/reviews.csv --model logreg

Upgrades:
  - TF-IDF with both word n-grams (1, 3) and character n-grams (3, 5) with sublinear TF scaling
  - Logistic Regression with balanced class weights
  - Support for Tanglish, typos, and informal review normalization
  - Outputs evaluation metrics (Classification Report & Confusion Matrix)
"""
import argparse
import os
import sys
import time

import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline, FeatureUnion
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.linear_model import LogisticRegression
from sklearn.svm import LinearSVC

# Make sure the project root is on the path
sys.path.insert(0, os.path.dirname(__file__))

from app.ml.preprocessor import preprocess

MODEL_PATH = os.path.join("app", "ml", "sentiment_model.pkl")
DEFAULT_CSV = os.path.join("data", "reviews.csv")

# ─────────────────────────────────────────────────────────────────────────────
#  Feature Extractors: Word (1, 3) + Char_wb (3, 5) n-grams
# ─────────────────────────────────────────────────────────────────────────────

def build_features():
    word_tfidf = TfidfVectorizer(
        analyzer="word",
        ngram_range=(1, 3),
        max_features=25_000,
        sublinear_tf=True,
        min_df=2,
        strip_accents="unicode",
    )
    char_tfidf = TfidfVectorizer(
        analyzer="char_wb",
        ngram_range=(3, 5),
        max_features=25_000,
        sublinear_tf=True,
        min_df=2,
        strip_accents="unicode",
    )
    return FeatureUnion([
        ("word_tfidf", word_tfidf),
        ("char_tfidf", char_tfidf),
    ])


MODELS = {
    "logreg": LogisticRegression(
        max_iter=2000,
        C=3.0,
        solver="lbfgs",
        class_weight="balanced",
        random_state=42,
    ),
    "nb": MultinomialNB(alpha=0.3),
    "svm": LinearSVC(C=1.5, max_iter=3000, class_weight="balanced", random_state=42),
}


# ─────────────────────────────────────────────────────────────────────────────
#  Fallback Built-in Data (Used only if CSV is not found)
# ─────────────────────────────────────────────────────────────────────────────

def _builtin_data():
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
        "Worthformoney battrry backup awsm and supr fast.",
        "Paisa vasool! Best device in this budget range, sema quality.",
        "Ekdum mast product! Packing super and works flawlessly.",
    ] * 20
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
    ] * 20
    neutral = [
        "The product is okay. Nothing special but gets the job done.",
        "It is an average product. Works fine for basic tasks.",
        "Average ah irukku intha product. Nothing extraordinary.",
        "Intha price ku paravala da. Basic use ku chalega.",
        "Sumar ah irukku. Camera average, but battery ok ok.",
        "Theek thaak product. Romba perusa onnum illa, chalega.",
        "Fair product. Neither impressed nor disappointed.",
        "Decent product. Camera is average but battery is okay.",
    ] * 25

    texts = positive + negative + neutral
    labels = (["positive"] * len(positive) +
              ["negative"] * len(negative) +
              ["neutral"] * len(neutral))
    return texts, labels


# ─────────────────────────────────────────────────────────────────────────────
#  Training logic
# ─────────────────────────────────────────────────────────────────────────────

def train(csv_path: str = None, model_name: str = "logreg", test_size: float = 0.2):
    print(f"\n{'='*60}")
    print("  SentimentIQ — ML Model Trainer (Word + Char n-gram Pipeline)")
    print(f"{'='*60}\n")

    if not csv_path and os.path.exists(DEFAULT_CSV):
        csv_path = DEFAULT_CSV

    if csv_path and os.path.exists(csv_path):
        print(f"[INFO] Loading dataset from: {csv_path}")
        df = pd.read_csv(csv_path)
        assert "text" in df.columns and "label" in df.columns, \
            "CSV must contain 'text' and 'label' columns."
        df = df.dropna(subset=["text", "label"])
        df["label"] = df["label"].astype(str).str.lower().str.strip()
        df = df[df["label"].isin(["positive", "negative", "neutral"])]
        texts  = df["text"].tolist()
        labels = df["label"].tolist()
        print(f"[INFO] Loaded {len(texts)} validated records from CSV.")
    else:
        print("[INFO] No CSV found — using built-in bootstrap dataset.")
        texts, labels = _builtin_data()
        print(f"[INFO] Built-in dataset: {len(texts)} records.")

    # ── Preprocess ────────────────────────────────────────────────────────────
    print("[INFO] Preprocessing text corpus with slang & typo normalizer...")
    t0 = time.time()
    cleaned = [preprocess(t) for t in texts]
    print(f"[INFO] Preprocessed {len(cleaned)} reviews in {time.time()-t0:.2f}s")

    # ── Stratified Train/Test Split ───────────────────────────────────────────
    X_train, X_test, y_train, y_test = train_test_split(
        cleaned, labels, test_size=test_size, random_state=42, stratify=labels
    )
    print(f"[INFO] Training set: {len(X_train)}  |  Testing set: {len(X_test)}")

    # ── Build & Train Pipeline ────────────────────────────────────────────────
    features = build_features()
    clf = MODELS.get(model_name, MODELS["logreg"])
    pipeline = Pipeline([
        ("features", features),
        ("clf", clf)
    ])

    print(f"[INFO] Training model ({model_name}) with word & character TF-IDF...")
    t1 = time.time()
    pipeline.fit(X_train, y_train)
    print(f"[INFO] Training completed in {time.time()-t1:.2f}s")

    # ── Evaluation ────────────────────────────────────────────────────────────
    y_pred = pipeline.predict(X_test)
    print("\n[RESULTS] Classification Report:")
    print(classification_report(y_test, y_pred, digits=4))

    print("[RESULTS] Confusion Matrix:")
    labels_order = ["negative", "neutral", "positive"]
    cm = confusion_matrix(y_test, y_pred, labels=labels_order)
    print(f"           neg  neu  pos")
    for row_label, row in zip(["neg", "neu", "pos"], cm):
        print(f"  {row_label:4s}:  {row}")

    # ── Persist to Disk ───────────────────────────────────────────────────────
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    joblib.dump(pipeline, MODEL_PATH)
    size_kb = os.path.getsize(MODEL_PATH) / 1024
    print(f"\n[INFO] Model serialized & saved -> {MODEL_PATH} ({size_kb:.1f} KB)")
    print(f"{'='*60}\n")
    return pipeline


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Train SentimentIQ ML model")
    parser.add_argument("--csv", type=str, default=None,
                        help=f"Path to training CSV (default: {DEFAULT_CSV})")
    parser.add_argument("--model", type=str, default="logreg",
                        choices=["logreg", "nb", "svm"],
                        help="Classifier: logreg | nb | svm (default: logreg)")
    parser.add_argument("--test-size", type=float, default=0.2,
                        help="Fraction of data for test split (default: 0.2)")
    args = parser.parse_args()
    train(csv_path=args.csv, model_name=args.model, test_size=args.test_size)
