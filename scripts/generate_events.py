"""Write a reproducible fictional ecommerce event log using the standard library."""

import argparse
import csv
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from random import Random
from tempfile import NamedTemporaryFile


FIELDS = (
    "event_id", "user_id", "session_id", "occurred_at", "event_name",
    "channel", "device", "revenue_usd", "transaction_id", "cart_value_usd",
)
STAGES = ("landing", "view_item", "add_to_cart", "begin_checkout", "purchase")
CHANNELS = ("Organic Search", "Paid Search", "Direct", "Social", "Email", "Referral")
CHANNEL_WEIGHTS = (27, 24, 20, 16, 9, 4)
DEVICES = ("Mobile", "Desktop", "Tablet")
MOBILE_SHARES = (0.62, 0.64, 0.61, 0.86, 0.68, 0.54)
# Relative intent affects browsing and adding items to the basket.
CHANNEL_INTENT = (0.01, 0.04, 0.02, -0.13, 0.11, 0.02)
DEVICE_PROGRESSION = {
    "Mobile": (0.69, 0.31, 0.53, 0.39),
    "Desktop": (0.76, 0.35, 0.59, 0.58),
    "Tablet": (0.71, 0.32, 0.56, 0.46),
}
HOUR_WEIGHTS = (4, 3, 2, 2, 2, 3, 5, 8, 11, 13, 14, 16,
                18, 16, 15, 14, 15, 17, 20, 22, 22, 19, 13, 8)
WEEKDAY_WEIGHTS = (0.97, 0.98, 1.00, 1.02, 1.13, 0.96, 0.94)
DEFAULT_SEED = 20261202


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def money(cents):
    if cents is None:
        return ""
    return f"{cents // 100}.{cents % 100:02d}"
