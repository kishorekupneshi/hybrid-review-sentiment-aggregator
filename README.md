# Hybrid Review Sentiment Aggregator

A pipeline combining deterministic normalization and anomaly rules (SKU/ASIN canonicalization, duplicate suppression, rating-vs-sentiment mismatch flags) with a pluggable sentiment scorer for multi-source product reviews.

## Pipeline Flow

```mermaid
flowchart LR
    Raw[Raw Reviews] --> Norm[SKU/ASIN Normalize + Dedupe]
    Norm --> Rules[Deterministic Rules & Classifier Hook]
    Rules --> Mismatch[Rating/Sentiment Mismatch Flag]
    Rules --> Agg[Per-Product Summary & Markdown]
