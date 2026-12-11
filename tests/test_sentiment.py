"""
Unit tests for the 75/25 sentiment scoring model.
"""
import unittest
from app.services.score import (
    score_review,
    calculate_sentiment,
    rating_to_score,
    TEXT_WEIGHT,
    RATING_WEIGHT,
    SENTIMENT_THRESHOLD,
)


class SentimentScoringTests(unittest.TestCase):

    def test_config_weights(self):
        """Verify weights and threshold config constants."""
        self.assertEqual(TEXT_WEIGHT, 0.75)
        self.assertEqual(RATING_WEIGHT, 0.25)
        self.assertEqual(SENTIMENT_THRESHOLD, 0.20)
        self.assertAlmostEqual(TEXT_WEIGHT + RATING_WEIGHT, 1.0)

    def test_rating_scale(self):
        """Verify rating to score linear conversion."""
        self.assertEqual(rating_to_score(1), -1.0)
        self.assertEqual(rating_to_score(2), -0.5)
        self.assertEqual(rating_to_score(3), 0.0)
        self.assertEqual(rating_to_score(4), 0.5)
        self.assertEqual(rating_to_score(5), 1.0)
        self.assertIsNone(rating_to_score(None))
        self.assertIsNone(rating_to_score(0))
        self.assertIsNone(rating_to_score(6))

    def test_five_stars_great_product(self):
        """5 stars + 'great product' -> Positive."""
        res = score_review("great product", rating=5)
        self.assertEqual(res["label"], "positive")
        self.assertGreater(res["composite_score"], 0.20)

    def test_one_star_terrible(self):
        """1 star + 'terrible' -> Negative."""
        res = score_review("terrible", rating=1)
        self.assertEqual(res["label"], "negative")
        self.assertLess(res["composite_score"], -0.20)

    def test_five_stars_terrible_words_win(self):
        """5 stars + 'terrible' -> Negative (words dominate with 75% weight)."""
        res = score_review("terrible", rating=5)
        self.assertEqual(res["label"], "negative")
        self.assertLess(res["composite_score"], -0.20)

    def test_one_star_great_product_words_win(self):
        """1 star + 'great product' -> Positive (words dominate with 75% weight)."""
        res = score_review("great product", rating=1)
        self.assertEqual(res["label"], "positive")
        self.assertGreater(res["composite_score"], 0.20)

    def test_no_rating_great_product(self):
        """No rating + 'great product' -> Positive (100% text score)."""
        res = score_review("great product", rating=None)
        self.assertEqual(res["label"], "positive")
        self.assertGreater(res["composite_score"], 0.20)

    def test_three_stars_okay_product(self):
        """3 stars + 'okay product' -> Neutral."""
        res = score_review("okay product", rating=3)
        self.assertEqual(res["label"], "neutral")
        self.assertTrue(-0.20 <= res["composite_score"] <= 0.20)

    def test_empty_text_rating_fallback(self):
        """Empty or very short text -> falls back to rating with low confidence."""
        res = score_review("", rating=5)
        self.assertEqual(res["label"], "positive")
        self.assertEqual(res["confidence"], 50.0)

        res_neg = score_review("ok", rating=1)
        self.assertEqual(res_neg["label"], "negative")
        self.assertEqual(res_neg["confidence"], 50.0)


if __name__ == "__main__":
    unittest.main()

