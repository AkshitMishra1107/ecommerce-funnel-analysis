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


def generate_events(sessions, seed, start_date, days):
    rng = Random(seed)
    calendar = [start_date + timedelta(days=offset) for offset in range(days)]
    day_weights = [WEEKDAY_WEIGHTS[day.weekday()] for day in calendar]
    repeat_users = []
    event_number = 0

    for session_number in range(1, sessions + 1):
        repeat_visit = bool(repeat_users) and rng.random() < 0.23
        if repeat_visit:
            user_number = rng.choice(repeat_users)
        else:
            user_number = session_number
            repeat_users.append(user_number)

        channel_index = rng.choices(range(len(CHANNELS)), weights=CHANNEL_WEIGHTS)[0]
        channel = CHANNELS[channel_index]
        mobile_share = MOBILE_SHARES[channel_index]
        device = rng.choices(DEVICES, weights=(mobile_share, 0.95 - mobile_share, 0.05))[0]
        view_rate, cart_rate, checkout_rate, purchase_rate = DEVICE_PROGRESSION[device]
        intent = CHANNEL_INTENT[channel_index]
        day = rng.choices(calendar, weights=day_weights)[0]
        hour = rng.choices(range(24), weights=HOUR_WEIGHTS)[0]
        clock = time(hour, rng.randrange(60), rng.randrange(60), tzinfo=timezone.utc)
        timestamp = datetime.combine(day, clock)
        user_id = f"user-{user_number:06d}"
        session_id = f"session-{session_number:06d}"
        cart_value = None
        journey = [(STAGES[0], None, None, "")]

        if rng.random() < view_rate + intent:
            views = rng.choices((1, 2, 3, 4), weights=(53, 28, 14, 5))[0]
            journey.extend((STAGES[1], None, None, "") for _ in range(views))
            if rng.random() < cart_rate + intent / 2 + 0.04 * repeat_visit:
                cart_value = rng.randrange(1195, 10000, 100)
                journey.append((STAGES[2], cart_value, None, ""))
                if rng.random() < 0.28:
                    cart_value += rng.randrange(995, 6000, 100)
                    journey.append((STAGES[2], cart_value, None, ""))
                if rng.random() < checkout_rate:
                    journey.append((STAGES[3], cart_value, None, ""))
                    if rng.random() < purchase_rate + intent / 3 + 0.06 * repeat_visit:
                        revenue = cart_value * 90 // 100 if rng.random() < 0.14 else cart_value
                        transaction = f"order-{session_number:06d}"
                        journey.append((STAGES[4], cart_value, revenue, transaction))

        for event_name, value, revenue, transaction in journey:
            event_number += 1
            yield (
                f"event-{event_number:08d}", user_id, session_id,
                timestamp.strftime("%Y-%m-%dT%H:%M:%SZ"), event_name,
                channel, device, money(revenue), transaction, money(value),
            )
            timestamp += timedelta(seconds=rng.randint(12, 135))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("data/local/synthetic_events.csv"))
    parser.add_argument("--sessions", type=positive_int, default=12_000)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--start-date", type=date.fromisoformat, default=date(2025, 9, 1))
    parser.add_argument("--days", type=positive_int, default=91)
    options = parser.parse_args()

    options.output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", newline="", dir=options.output.parent,
        prefix=f".{options.output.name}.", suffix=".tmp", delete=False,
    ) as file:
        temporary = Path(file.name)

    try:
        with temporary.open("w", encoding="utf-8", newline="") as file:
            writer = csv.writer(file, lineterminator="\n")
            writer.writerow(FIELDS)
            events = generate_events(options.sessions, options.seed, options.start_date, options.days)
            writer.writerows(events)
        temporary.replace(options.output)
    finally:
        temporary.unlink(missing_ok=True)

    print(f"Wrote {options.sessions:,} fictional sessions to {options.output} (seed {options.seed}).")


if __name__ == "__main__":
    main()
