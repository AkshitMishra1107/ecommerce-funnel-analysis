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


def analyze(input_path: str | Path) -> dict:
    """Return aggregate results for landing sessions in the supplied event log."""
    input_path = Path(input_path).resolve(strict=True)
    if not input_path.is_file():
        raise ValueError(f"Expected a CSV file at {input_path}")

    with duckdb.connect() as connection:
        connection.execute("SET TimeZone = 'UTC'")
        source = connection.read_csv(str(input_path), header=True, all_varchar=True, delimiter=",")
        missing_columns = REQUIRED_COLUMNS.difference(source.columns)
        if missing_columns:
            raise ValueError(f"Missing required CSV columns: {', '.join(sorted(missing_columns))}")
        source.create("input_events")
        connection.execute(Path(__file__).with_name("funnel.sql").read_text(encoding="utf-8"))
        overall, *segments = _query_rows(
            connection, "SELECT * FROM funnel_totals ORDER BY overall DESC, channel, device",
        )
        quality, = _query_rows(connection, "SELECT * FROM quality_totals")

    return {
        "schema_version": 1,
        "cohort_start": overall["cohort_start"],
        "cohort_end": overall["cohort_end"],
        **_metrics(overall),
        "quality": quality,
        "segments": [
            {
                "channel": row["channel"],
                "device": row["device"],
                "cohort_start": row["cohort_start"],
                "cohort_end": row["cohort_end"],
                **_metrics(row),
            }
            for row in segments
        ],
    }


def _query_rows(connection, query):
    result = connection.execute(query)
    columns = [column[0] for column in result.description]
    return [dict(zip(columns, row, strict=True)) for row in result.fetchall()]
