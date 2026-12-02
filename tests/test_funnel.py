import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from funnel_analysis import analyze


FIELDS = (
    "event_id", "user_id", "session_id", "occurred_at", "event_name",
    "channel", "device", "revenue_usd", "transaction_id", "cart_value_usd",
)
STAGES = ("landing", "view_item", "add_to_cart", "begin_checkout", "purchase")


def event(
    event_id, session_id, name, minute=0, *,
    user="u1", channel="Organic Search", device="mobile",
    revenue="", transaction="", occurred_at=None,
):
    return (
        event_id, user, session_id,
        occurred_at or f"2026-01-01T10:{minute:02d}:00Z",
        name, channel, device, revenue, transaction, "",
    )


def path(session, stages=STAGES, **attributes):
    return [
        event(f"{session}-{index:02d}", session, stage, index, **attributes)
        for index, stage in enumerate(stages)
    ]


class FunnelTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name)
        self.input_file = self.workspace / "events.csv"

    def write_events(self, rows, fields=FIELDS):
        with self.input_file.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.writer(stream)
            writer.writerow(fields)
            writer.writerows(rows)

    def test_closed_funnel_uses_composite_identity_and_event_id_ties(self):
        reversed_tie = [
            event("tie-02", "tied", "landing", 0),
            event("tie-01", "tied", "view_item", 0),
            event("tie-03", "tied", "add_to_cart", 1),
            event("tie-04", "tied", "begin_checkout", 1),
        ]
        retried = [
            event("retry-01", "retry", "landing", 0),
            event("retry-02", "retry", "begin_checkout", 1),
            event("retry-03", "retry", "view_item", 2),
            event("retry-04", "retry", "add_to_cart", 3),
            event("retry-05", "retry", "begin_checkout", 4),
        ]
        shared = path("shared", STAGES[:1]) + [
            event("shared-other", "shared", "view_item", 0, user="u2"),
        ]
        ordered_tie = [
            event(f"ordered-{index:02d}", "ordered", stage)
            for index, stage in enumerate(STAGES)
        ]
        without_checkout = path("skipped", STAGES[:3] + ("purchase",))
        self.write_events(
            list(reversed(ordered_tie + retried + shared + reversed_tie + without_checkout)),
        )

        summary = analyze(self.input_file)

        self.assertEqual([stage["sessions"] for stage in summary["stages"]], [5, 3, 3, 2, 1])
        self.assertEqual(
            [stage["dropoff_sessions"] for stage in summary["stages"]],
            [None, 2, 0, 1, 1],
        )
        self.assertEqual(summary["stages"][-1]["conversion_rate"], 0.2)
        self.assertEqual(summary["stages"][-1]["dropoff_rate"], 0.5)
        self.assertEqual(summary["quality"]["sessions_without_landing"], 1)
        self.assertEqual(summary["quality"]["sessions_with_tied_funnel_stages"], 2)
        self.assertEqual(summary["quality"]["purchase_events_without_ordered_checkout"], 1)

    def test_revenue_counts_each_order_once_and_rejects_non_usd_values(self):
        rows = []
        for session in ("a", "b", "c", "d", "e", "f"):
            rows.extend(path(session, STAGES[:4]))
        first_purchase = event("a-10", "a", "purchase", 10, transaction="first", revenue="100.10")
        rows.extend([
            first_purchase,
            first_purchase,
            event("a-10", "a", "purchase", 19, transaction="first", revenue="400"),
            event("b-10", "b", "purchase", 10, transaction="second"),
            event("b-11", "b", "purchase", 11, transaction="second", revenue="51.00"),
            event("c-10", "c", "purchase", 10, transaction="first", revenue="300"),
            event("c-11", "c", "purchase", 11, transaction="third", revenue="-80"),
            event("d-10", "d", "purchase", 10, revenue="1000"),
            event("e-10", "e", "purchase", 10, transaction="fourth", revenue="EUR 89.99"),
            event("e-11", "e", "purchase", 11, transaction="fourth", revenue="89.999"),
        ])
        self.write_events(rows)

        summary = analyze(self.input_file)
        revenue = summary["revenue"]

        self.assertEqual(summary["stages"][-1]["sessions"], 5)
        self.assertEqual(revenue["orders"], 4)
        self.assertEqual(revenue["orders_with_revenue"], 2)
        self.assertEqual(revenue["coverage"], {
            "eligible_purchase_events": 8,
            "events_with_transaction_id": 7,
            "events_with_usd_amount": 4,
        })
        self.assertEqual(revenue["actual_revenue_usd"], 151.10)
        self.assertEqual(revenue["average_order_value_usd"], 75.55)
        self.assertEqual(revenue["checkout_abandoners"], 1)
        self.assertEqual(
            revenue["scenarios"][1],
            {
                "recovery_rate": 0.10,
                "expected_orders": 0.1,
                "expected_purchase_sessions": 0.1,
                "estimated_revenue_usd": 7.56,
            },
        )
        self.assertEqual(summary["quality"]["duplicate_event_rows"], 2)
        self.assertEqual(summary["quality"]["conflicting_event_ids"], 1)
        self.assertEqual(summary["quality"]["duplicate_transaction_rows"], 3)
        self.assertEqual(summary["quality"]["conflicting_transaction_values"], 1)
        self.assertEqual(summary["quality"]["purchase_events_invalid_revenue"], 3)
        self.assertEqual(summary["quality"]["purchase_events_missing_transaction_id"], 1)

    def test_segments_use_first_landing_and_keep_order_attribution_additive(self):
        left = [
            event(
                "a-00", "a", "landing", channel="Email", device="desktop",
                occurred_at="2026-01-01T23:30:00-05:00",
            ),
            *[
                event(f"a-0{index}", "a", stage, index)
                for index, stage in enumerate(STAGES[1:4], start=1)
            ],
            event("a-04", "a", "purchase", 4, transaction="t1"),
        ]
        left = [
            row if index == 0 else (*row[:3], f"2026-01-02T04:3{index}:00Z", *row[4:])
            for index, row in enumerate(left)
        ]
        right = path("b", STAGES[:4]) + [
            event(
                "b-04", "b", "purchase", transaction="t1", revenue="25",
                occurred_at="2026-01-03T00:00:00Z",
            ),
        ]
        self.write_events(left + right)
        summary = analyze(self.input_file)

        self.assertEqual(summary["cohort_start"], "2026-01-01")
        self.assertEqual(summary["cohort_end"], "2026-01-02")
        segments = summary["segments"]
        self.assertEqual([(row["channel"], row["device"]) for row in segments], [
            ("Email", "desktop"), ("Organic Search", "mobile"),
        ])
        self.assertEqual([row["stages"][-1]["sessions"] for row in segments], [1, 1])
        self.assertEqual([row["revenue"]["orders"] for row in segments], [1, 0])
        self.assertEqual([row["revenue"]["actual_revenue_usd"] for row in segments], [25.0, 0.0])
        self.assertEqual([row["revenue"]["coverage"] for row in segments], [
            {
                "eligible_purchase_events": 1,
                "events_with_transaction_id": 1,
                "events_with_usd_amount": 0,
            },
            {
                "eligible_purchase_events": 1,
                "events_with_transaction_id": 1,
                "events_with_usd_amount": 1,
            },
        ])

    def test_unobserved_orders_and_revenue_are_distinct_from_a_real_zero(self):
        self.write_events(
            path("unobserved", device="mobile")
            + path("free", STAGES[:4], device="desktop")
            + [event("free-04", "free", "purchase", 4, transaction="free", revenue="0")],
        )

        summary = analyze(self.input_file)
        desktop, mobile = (segment["revenue"] for segment in summary["segments"])

        self.assertEqual(desktop["orders"], 1)
        self.assertEqual(desktop["orders_with_revenue"], 1)
        self.assertEqual(desktop["actual_revenue_usd"], 0.0)
        self.assertEqual(desktop["average_order_value_usd"], 0.0)
        self.assertIsNone(mobile["orders"])
        self.assertIsNone(mobile["actual_revenue_usd"])
        self.assertIsNone(mobile["average_order_value_usd"])
        self.assertEqual(mobile["coverage"], {
            "eligible_purchase_events": 1,
            "events_with_transaction_id": 0,
            "events_with_usd_amount": 0,
        })
        self.assertEqual(summary["revenue"]["orders"], 1)
        self.assertEqual(summary["revenue"]["coverage"]["eligible_purchase_events"], 2)

    def test_purchase_events_with_no_transaction_ids_or_amounts_do_not_imply_zero_revenue(self):
        self.write_events(path("missing") + path("abandoned", STAGES[:4]))

        revenue = analyze(self.input_file)["revenue"]

        self.assertIsNone(revenue["orders"])
        self.assertIsNone(revenue["actual_revenue_usd"])
        self.assertEqual(revenue["orders_with_revenue"], 0)
        self.assertEqual(revenue["coverage"], {
            "eligible_purchase_events": 1,
            "events_with_transaction_id": 0,
            "events_with_usd_amount": 0,
        })
        self.assertEqual(revenue["scenarios"][1]["expected_purchase_sessions"], 0.1)
        self.assertIsNone(revenue["scenarios"][1]["estimated_revenue_usd"])

    def test_recovery_estimate_rounds_after_applying_the_recovery_rate(self):
        orders = [
            event(f"order-{index}", "buyer", "purchase", 4, transaction=f"txn-{index}", revenue=amount)
            for index, amount in enumerate(("20", "20", "20", "20", "10", "10.01"))
        ]
        abandoned = [
            row
            for index in range(15)
            for row in path(f"abandoned-{index}", STAGES[:4])
        ]
        self.write_events(path("buyer", STAGES[:4]) + orders + abandoned)

        recovery = analyze(self.input_file)["revenue"]["scenarios"][2]

        self.assertEqual(recovery["expected_purchase_sessions"], 3.0)
        self.assertEqual(recovery["estimated_revenue_usd"], 50.01)

    def test_invalid_events_are_reported_without_receiving_funnel_credit(self):
        self.write_events([
            event("", "a", "landing"),
            event("missing-identity", "a", "landing", user=""),
            event("bad-date", "a", "landing", occurred_at="yesterday"),
            event("bad-event", "a", "enter_store"),
            event("valid", "a", "landing", channel="", device=""),
        ])

        summary = analyze(self.input_file)
        quality = summary["quality"]

        self.assertEqual(quality["input_rows"], 5)
        self.assertEqual(quality["invalid_rows"], 4)
        self.assertEqual(quality["valid_events"], 1)
        self.assertEqual(quality["rows_missing_event_id"], 1)
        self.assertEqual(quality["rows_missing_session_identity"], 1)
        self.assertEqual(quality["rows_invalid_timestamp"], 1)
        self.assertEqual(quality["rows_invalid_event_name"], 1)
        self.assertEqual(summary["segments"][0]["channel"], "Unknown")
        self.assertEqual(summary["segments"][0]["device"], "Unknown")

    def test_empty_cohort_has_undefined_rates_and_revenue_estimates(self):
        self.write_events([])

        summary = analyze(self.input_file)

        self.assertIsNone(summary["cohort_start"])
        self.assertEqual(summary["segments"], [])
        self.assertEqual([stage["sessions"] for stage in summary["stages"]], [0, 0, 0, 0, 0])
        self.assertIsNone(summary["stages"][0]["conversion_rate"])
        self.assertIsNone(summary["stages"][1]["dropoff_rate"])
        self.assertEqual(summary["revenue"]["orders"], 0)
        self.assertEqual(summary["revenue"]["actual_revenue_usd"], 0.0)
        self.assertIsNone(summary["revenue"]["average_order_value_usd"])
        self.assertIsNone(summary["revenue"]["scenarios"][0]["estimated_revenue_usd"])

    def test_cli_writes_summary_and_csv_exports(self):
        self.write_events(path("guest", STAGES[:3]))
        output = self.workspace / "output"

        run = subprocess.run(
            [sys.executable, "-m", "funnel_analysis", "run",
             "--input", str(self.input_file), "--output", str(output)],
            capture_output=True, text=True, check=False,
        )

        self.assertEqual(run.returncode, 0, run.stderr)
        with (output / "summary.json").open(encoding="utf-8") as stream:
            summary = json.load(stream)
        self.assertEqual(summary["schema_version"], 1)
        self.assertEqual([stage["sessions"] for stage in summary["stages"]], [1, 1, 1, 0, 0])
        with (output / "funnel.csv").open(newline="", encoding="utf-8") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 5)
        with (output / "segments.csv").open(newline="", encoding="utf-8") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 5)
        with (output / "scenarios.csv").open(newline="", encoding="utf-8") as stream:
            self.assertEqual(len(list(csv.DictReader(stream))), 3)

    def test_missing_columns_are_named(self):
        self.write_events([], fields=FIELDS[:-2])

        with self.assertRaisesRegex(ValueError, "cart_value_usd, transaction_id"):
            analyze(self.input_file)


if __name__ == "__main__":
    unittest.main()
