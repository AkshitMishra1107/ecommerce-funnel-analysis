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
