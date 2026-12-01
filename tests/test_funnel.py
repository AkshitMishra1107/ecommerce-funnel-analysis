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
