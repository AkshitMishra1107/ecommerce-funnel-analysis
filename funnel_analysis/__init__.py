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
SCENARIO_FIELDS = (
    "recovery_rate", "expected_orders", "expected_purchase_sessions", "estimated_revenue_usd",
)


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


def _metrics(row):
    stages = []
    previous_sessions = None
    landing_sessions = row["landing"]
    for name, label in STAGES:
        sessions = row[name]
        dropoff = previous_sessions - sessions if previous_sessions is not None else None
        stages.append({
            "stage": name,
            "label": label,
            "sessions": sessions,
            "conversion_rate": sessions / landing_sessions if landing_sessions else None,
            "dropoff_sessions": dropoff,
            "dropoff_rate": dropoff / previous_sessions if previous_sessions else None,
        })
        previous_sessions = sessions

    abandoners = row["begin_checkout"] - row["purchase"]
    purchase_events = row["eligible_purchase_events"]
    events_with_order_id = row["events_with_transaction_id"]
    actual_revenue = row["actual_revenue_usd"]
    valued_orders = row["orders_with_revenue"]
    orders = None if purchase_events and not events_with_order_id else row["orders"]
    revenue_unavailable = orders is None or (orders > 0 and not valued_orders)
    order_value = actual_revenue / valued_orders if valued_orders else None
    return {
        "stages": stages,
        "revenue": {
            "orders": orders,
            "orders_with_revenue": valued_orders,
            "actual_revenue_usd": None if revenue_unavailable else float(actual_revenue),
            "average_order_value_usd": float(order_value) if order_value is not None else None,
            "checkout_abandoners": abandoners,
            "scenarios": [
                _scenario(rate, abandoners, actual_revenue, valued_orders)
                for rate in RECOVERY_RATES
            ],
            "coverage": {
                "eligible_purchase_events": purchase_events,
                "events_with_transaction_id": events_with_order_id,
                "events_with_usd_amount": row["events_with_usd_amount"],
            },
        },
    }


def _scenario(rate, abandoners, actual_revenue, valued_orders):
    expected_sessions = rate * abandoners
    estimated_revenue = None
    if valued_orders:
        estimate = expected_sessions * actual_revenue / valued_orders
        amount = estimate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        estimated_revenue = float(amount)
    return {
        "recovery_rate": float(rate),
        "expected_orders": float(expected_sessions),
        "expected_purchase_sessions": float(expected_sessions),
        "estimated_revenue_usd": estimated_revenue,
    }


def write_report(summary: dict, output_dir: str | Path) -> None:
    """Write the aggregate JSON and CSV exports to the output directory."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output_dir) as temporary_directory:
        pending = Path(temporary_directory)
        _write_csv(pending / "funnel.csv", STAGE_FIELDS, summary["stages"])
        _write_csv(
            pending / "segments.csv",
            ("channel", "device", *STAGE_FIELDS),
            (
                {"channel": segment["channel"], "device": segment["device"], **stage}
                for segment in summary["segments"]
                for stage in segment["stages"]
            ),
        )
        _write_csv(pending / "scenarios.csv", SCENARIO_FIELDS, summary["revenue"]["scenarios"])
        (pending / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, allow_nan=False, indent=2) + "\n",
            encoding="utf-8",
        )
        for filename in ("funnel.csv", "segments.csv", "scenarios.csv", "summary.json"):
            (pending / filename).replace(output_dir / filename)


def _write_csv(path, fields, records):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(records)
