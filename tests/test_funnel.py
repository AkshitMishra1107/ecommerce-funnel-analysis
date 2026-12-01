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
        ]
        retried = [
            event("retry-01", "retry", "landing", 0),
            event("retry-02", "retry", "begin_checkout", 1),
            event("retry-03", "retry", "view_item", 2),
            event("retry-04", "retry", "add_to_cart", 3),
            event("retry-05", "retry", "begin_checkout", 4),
        ]
        shared = path("shared", STAGES[:1]) + [
            event("shared-other", "shared", "view_item", 1, user="u2"),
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
        self.assertEqual(summary["quality"]["purchase_events_without_ordered_checkout"], 1)
