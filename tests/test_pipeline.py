import unittest

from review_aggregator.pipeline import (
    ReviewInput,
    normalize_product_id,
    process_reviews,
    render_summary_markdown,
)


class TestHybridReviewAggregator(unittest.TestCase):
    def test_sku_normalization_deduplication_and_mismatch_detection(self) -> None:
        reviews = [
            ReviewInput(
                product_id="b08xyz-123",
                product_name="Wireless Mouse",
                rating=5.0,
                text="Arrived broken and stopped clicking after ten minutes",
                source="external",
            ),
            ReviewInput(
                product_id="B08XYZ123",
                product_name="Wireless Mouse",
                rating=5.0,
                text="Arrived broken and stopped clicking after ten minutes",
                source="internal",
            ),
            ReviewInput(
                product_id="b08xyz123",
                product_name="Wireless Mouse",
                rating=5.0,
                text="Great quality and smooth tracking",
                source="internal",
            ),
        ]

        summary = process_reviews(reviews)
        self.assertIn("B08XYZ123", summary)
        row = summary["B08XYZ123"]

        # Duplicate review should be collapsed from 3 inputs to 2 unique reviews
        self.assertEqual(row["review_count"], 2)
        self.assertEqual(row["negative"], 1)
        self.assertEqual(row["positive"], 1)
        self.assertEqual(row["mismatches"], 1)

        md = render_summary_markdown(summary)
        self.assertIn("B08XYZ123", md)

    def test_custom_ai_classifier_hook_override(self) -> None:
        def custom_ai_scorer(rating: float, text: str) -> str:
            if "battery" in text.lower():
                return "NEUTRAL"
            return "POSITIVE"

        reviews = [
            ReviewInput(
                product_id="SKU-99",
                product_name="Smart Lamp",
                rating=4.0,
                text="Battery life is average at best",
            )
        ]
        summary = process_reviews(reviews, scorer=custom_ai_scorer)
        self.assertEqual(summary["SKU99"]["neutral"], 1)
        self.assertEqual(normalize_product_id("sku-99"), "SKU99")


if __name__ == "__main__":
    unittest.main()
