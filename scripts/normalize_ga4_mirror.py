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


def normalize(source, destination):
    events = csv.DictReader(source)
    missing = REQUIRED.difference(events.fieldnames or ())
    if missing:
        raise ValueError(f"missing columns: {', '.join(sorted(missing))}")

    writer = csv.writer(destination, lineterminator="\n")
    writer.writerow(FIELDS)
    rows_written = 0
    rows_skipped = 0
    for row_number, row in enumerate(events, start=1):
        stage = SOURCE_STAGES.get(row["event_name"])
        pseudo_id = (row["user_pseudo_id"] or "").strip()
        session = (row["session_id"] or "").strip()
        if stage is None or pseudo_id.lower() in MISSING or not session.isdecimal() or int(session) == 0:
            rows_skipped += 1
            continue

        timestamp = row["event_time"] or ""
        try:
            if not timestamp.endswith(" UTC"):
                raise ValueError("expected an explicit UTC time")
            event_time = datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S.%f UTC")
        except ValueError as error:
            raise ValueError(f"invalid event_time at source row {row_number}") from error

        user_id = sha256(f"ga4-user:{pseudo_id}".encode()).hexdigest()
        session_id = sha256(f"ga4-session:{pseudo_id}:{session}".encode()).hexdigest()
        channel = channel_for(row["traffic_source"] or "", row["traffic_medium"] or "")
        device = (row["device_category"] or "").strip().lower()
        device = device.title() if device in {"desktop", "mobile", "tablet"} else "Unknown"
        tie_order, event_name = stage
        writer.writerow((
            f"ga4-event-{tie_order}-{row_number:08d}", user_id, session_id,
            f"{event_time.isoformat(timespec='microseconds')}Z", event_name,
            channel, device, "", "", "",
        ))
        rows_written += 1

    return rows_written, rows_skipped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/local/raw_ga4_events.csv"))
    parser.add_argument("--output", type=Path, default=Path("data/local/ga4_mirror_events.csv"))
    options = parser.parse_args()
    if options.input.resolve() == options.output.resolve():
        parser.error("input and output must refer to different files")

    options.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with options.input.open(newline="", encoding="utf-8-sig") as source, NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=options.output.parent,
            prefix=f".{options.output.name}.", suffix=".tmp", delete=False,
        ) as destination:
            temporary = Path(destination.name)
            written, skipped = normalize(source, destination)
        temporary.replace(options.output)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"GA4 normalization failed: {error}\n")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

    print(f"Wrote {written:,} observed events to {options.output}. Skipped {skipped:,} rows.")


if __name__ == "__main__":
    main()
