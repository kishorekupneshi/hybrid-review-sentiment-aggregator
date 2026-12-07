import hashlib
import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple


@dataclass
class ReviewInput:
    product_id: str
    product_name: str
    rating: float
    text: str
    source: str = "internal"


@dataclass
class ScoredReview:
    canonical_id: str
    product_name: str
    source: str
    rating: float
    sentiment: str
    mismatch_flag: bool
    text: str


ScorerFn = Callable[[float, str], str]


# Canonicalize SKU/ASIN identifiers to uppercase alphanumeric keys so aliases map together
def normalize_product_id(raw_id: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9]", "", raw_id or "").upper()
    if not cleaned:
        raise ValueError("product_id cannot be empty.")
    return cleaned


# Deterministic first-pass classifier based on star rating and explicit keyword cues
def deterministic_sentiment_scorer(rating: float, text: str) -> str:
    lowered = text.lower()
    strong_negative_terms = ("broken", "defective", "terrible", "scam", "useless", "worst", "refund")
    strong_positive_terms = ("excellent", "love it", "awesome", "fantastic", "great quality", "five stars")

    if rating <= 2.0 or any(term in lowered for term in strong_negative_terms):
        return "NEGATIVE"
    if rating >= 4.0 and not any(term in lowered for term in strong_negative_terms):
        return "POSITIVE"
    if any(term in lowered for term in strong_positive_terms) and rating >= 3.0:
        return "POSITIVE"
    return "NEUTRAL"


# Detect reviews where star rating contradicts sentiment (e.g., 5 stars with a defect complaint)
def has_rating_text_mismatch(rating: float, sentiment: str) -> bool:
    if rating >= 4.0 and sentiment == "NEGATIVE":
        return True
    if rating <= 2.0 and sentiment == "POSITIVE":
        return True
    return False


def _review_fingerprint(canonical_id: str, rating: float, text: str) -> str:
    normalized_text = " ".join(text.lower().split())
    payload = f"{canonical_id}|{rating:.1f}|{normalized_text}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def process_reviews(
    reviews: List[ReviewInput],
    scorer: Optional[ScorerFn] = None,
) -> Dict[str, Dict[str, object]]:
    active_scorer = scorer or deterministic_sentiment_scorer
    seen_fingerprints = set()
    by_product: Dict[str, Dict[str, object]] = {}

    for item in reviews:
        if not 1.0 <= item.rating <= 5.0:
            raise ValueError(f"Rating must be between 1.0 and 5.0, got {item.rating}.")

        cid = normalize_product_id(item.product_id)
        fp = _review_fingerprint(cid, item.rating, item.text)
        if fp in seen_fingerprints:
            continue
        seen_fingerprints.add(fp)

        sentiment = active_scorer(item.rating, item.text)
        mismatch = has_rating_text_mismatch(item.rating, sentiment)

        if cid not in by_product:
            by_product[cid] = {
                "canonical_id": cid,
                "product_name": item.product_name.strip(),
                "review_count": 0,
                "avg_rating": 0.0,
                "positive": 0,
                "neutral": 0,
                "negative": 0,
                "mismatches": 0,
                "_rating_sum": 0.0,
                "items": [],
            }

        bucket = by_product[cid]
        bucket["review_count"] = int(bucket["review_count"]) + 1
        bucket["_rating_sum"] = float(bucket["_rating_sum"]) + float(item.rating)
        bucket["avg_rating"] = round(float(bucket["_rating_sum"]) / int(bucket["review_count"]), 2)

        s_key = sentiment.lower()
        if s_key in ("positive", "neutral", "negative"):
            bucket[s_key] = int(bucket[s_key]) + 1
        if mismatch:
            bucket["mismatches"] = int(bucket["mismatches"]) + 1

        scored_items: List[ScoredReview] = bucket["items"]  # type: ignore[assignment]
        scored_items.append(
            ScoredReview(
                canonical_id=cid,
                product_name=item.product_name.strip(),
                source=item.source,
                rating=item.rating,
                sentiment=sentiment,
                mismatch_flag=mismatch,
                text=item.text.strip(),
            )
        )

    for bucket in by_product.values():
        bucket.pop("_rating_sum", None)

    return by_product


def render_summary_markdown(aggregated: Dict[str, Dict[str, object]]) -> str:
    lines = [
        "# Hybrid Product Review Sentiment Summary",
        "",
        "| Product ID | Product Name | Reviews | Avg Rating | Positive | Neutral | Negative | Mismatches |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for cid in sorted(aggregated.keys()):
        row = aggregated[cid]
        lines.append(
            f"| `{row['canonical_id']}` | {row['product_name']} | {row['review_count']} | "
            f"{row['avg_rating']} | {row['positive']} | {row['neutral']} | {row['negative']} | {row['mismatches']} |"
        )
    return "\n".join(lines) + "\n"
