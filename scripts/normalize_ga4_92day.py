"""Normalize the Viacheslav Pomazan November 2020 to January 2021 GA4 export."""

import argparse
import csv
from collections import Counter
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from generate_events import FIELDS
from normalize_ga4_mirror import MISSING, SOURCE_STAGES, channel_for


REQUIRED = {
    "event_timestamp", "event_name", "user_session_id", "session_id",
    "device_category", "sourse", "medium",
}
EXTRA_STAGES = {"add_shipping_info", "add_payment_info"}


def normalize(source, destination):
    records = csv.DictReader(source)
    missing = REQUIRED.difference(records.fieldnames or ())
    if missing:
        raise ValueError(f"missing columns: {', '.join(sorted(missing))}")

    writer = csv.writer(destination, lineterminator="\n")
    writer.writerow(FIELDS)
    source_counts = Counter()
    written = 0
    missing_identity = 0
    for row_number, row in enumerate(records, start=1):
        source_stage = row["event_name"]
        source_counts[source_stage] += 1
        if source_stage in EXTRA_STAGES:
            continue
        if source_stage not in SOURCE_STAGES:
            raise ValueError(f"unexpected event type at source row {row_number}")

        composite = (row["user_session_id"] or "").strip()
        pseudo_id, separator, composite_session = composite.rpartition("+")
        session = (row["session_id"] or "").strip()
        if (
            not separator or pseudo_id.lower() in MISSING or not session.isdecimal()
            or int(session) == 0 or composite_session != session
        ):
            missing_identity += 1
            continue

        timestamp = row["event_timestamp"] or ""
        try:
            if not timestamp.endswith(" UTC"):
                raise ValueError("expected an explicit UTC time")
            event_time = datetime.fromisoformat(timestamp.removesuffix(" UTC"))
            if event_time.tzinfo is not None:
                raise ValueError("unexpected additional time zone")
        except ValueError as error:
            raise ValueError(f"invalid event_timestamp at source row {row_number}") from error

        user_id = sha256(f"ga4-user:{pseudo_id}".encode()).hexdigest()
        session_id = sha256(f"ga4-session:{pseudo_id}:{session}".encode()).hexdigest()
        channel = channel_for(row["sourse"] or "", row["medium"] or "")
        device = (row["device_category"] or "").strip().lower()
        device = device.title() if device in {"desktop", "mobile", "tablet"} else "Unknown"
        tie_order, event_name = SOURCE_STAGES[source_stage]
        writer.writerow((
            f"ga4-92day-{tie_order}-{row_number:08d}", user_id, session_id,
            f"{event_time.isoformat(timespec='microseconds')}Z", event_name,
            channel, device, "", "", "",
        ))
        written += 1

    return written, missing_identity, source_counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("data/local/ga4_92day_source.csv"))
    parser.add_argument("--output", type=Path, default=Path("data/local/ga4_92day_events.csv"))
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
            written, missing_identity, source_counts = normalize(source, destination)
        temporary.replace(options.output)
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"GA4 normalization failed: {error}\n")
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

    print(f"Wrote {written:,} observed events to {options.output}.")
    print(f"Skipped {missing_identity:,} core funnel rows with missing or inconsistent session identity.")
    print("Source event counts")
    for event_name, count in sorted(source_counts.items()):
        print(f"  {event_name} {count:,}")


if __name__ == "__main__":
    main()
