"""Build aggregate ecommerce funnels from a canonical event CSV."""

import csv
import json
import tempfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import duckdb


REQUIRED_COLUMNS = frozenset({
    "event_id", "user_id", "session_id", "occurred_at", "event_name",
    "channel", "device", "revenue_usd", "transaction_id", "cart_value_usd",
})
STAGES = (
    ("landing", "Landing"),
    ("view_item", "View item"),
    ("add_to_cart", "Add to cart"),
    ("begin_checkout", "Begin checkout"),
    ("purchase", "Purchase"),
)
RECOVERY_RATES = (Decimal("0.05"), Decimal("0.10"), Decimal("0.20"))
STAGE_FIELDS = (
    "stage", "label", "sessions", "conversion_rate", "dropoff_sessions", "dropoff_rate",
)
SCENARIO_FIELDS = ("recovery_rate", "expected_orders", "estimated_revenue_usd")
