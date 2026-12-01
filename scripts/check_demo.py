"""Reconcile the public dashboard data against the deterministic default fixture."""
import json
import sys
from decimal import Decimal
from pathlib import Path


def main(path: Path) -> None:
    report = json.loads(path.read_text(encoding='utf-8'), parse_float=Decimal)
    expected = [12_000, 8_623, 2_912, 1_590, 772]
    observed = [stage['sessions'] for stage in report['stages']]
    if observed != expected:
        raise SystemExit(f'Demo funnel changed: expected {expected}, got {observed}')

    segmented = [sum(group['stages'][index]['sessions'] for group in report['segments'])
                 for index in range(len(expected))]
    if segmented != expected:
        raise SystemExit('Device and channel totals do not reconcile with the overall funnel.')

    revenue = report['revenue']
    ten_percent = next(item for item in revenue['scenarios'] if item['recovery_rate'] == Decimal('.1'))
    if (revenue['checkout_abandoners'], revenue['actual_revenue_usd'], ten_percent['estimated_revenue_usd']) != (
        818, Decimal('49990.80'), Decimal('5296.95'),
    ):
        raise SystemExit('Checkout abandonment or recovery figures changed.')
    if report['source']['display'] != 'Fictional demo data':
        raise SystemExit('The public dashboard must identify the demo data as fictional.')
    print('Verified five funnel totals, segment reconciliation, and recovery from 818 abandoned checkouts.')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
