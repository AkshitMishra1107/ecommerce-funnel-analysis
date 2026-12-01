"""Convert the pinned November 2020 GA4 mirror CSV into canonical funnel events."""

import argparse
import csv
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from generate_events import FIELDS


# Later stages sort first when timestamps tie. A tie supplies no evidence of
# the ordered progression required by the funnel.
SOURCE_STAGES = {
    "purchase": (0, "purchase"),
    "begin_checkout": (1, "begin_checkout"),
    "add_to_cart": (2, "add_to_cart"),
    "view_item": (3, "view_item"),
    "session_start": (4, "landing"),
}
MISSING = {"", "(not set)", "(data deleted)", "<other>", "null"}
REQUIRED = {
    "event_time", "event_name", "user_pseudo_id", "session_id",
    "device_category", "traffic_source", "traffic_medium",
}
SEARCH_SOURCES = {"google", "bing", "yahoo", "baidu", "duckduckgo", "yandex"}
CHANNELS = {
    "organic": "Organic Search",
    "referral": "Referral",
    "email": "Email",
    "social": "Social",
    "social-network": "Social",
    "social-media": "Social",
    "paid_social": "Social",
    "paid social": "Social",
    "paid_search": "Paid Search",
    "paidsearch": "Paid Search",
    "paid search": "Paid Search",
}


def channel_for(source, medium):
    source, medium = source.strip().lower(), medium.strip().lower()
    if source == "(direct)" and medium in {"", "(none)"}:
        return "Direct"
    if medium in MISSING or medium == "(none)":
        return "Unknown"
    if medium in {"cpc", "ppc"} and source.split(".")[0] in SEARCH_SOURCES:
        return "Paid Search"
    return CHANNELS.get(medium, "Other")
