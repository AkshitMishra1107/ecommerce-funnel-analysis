"""Verify the published quarter against the audited GA4 aggregate."""
import json
import sys
from pathlib import Path


def main(path: Path) -> None:
    report = json.loads(path.read_text(encoding='utf-8'))
    expected = [354_857, 74_974, 14_043, 5_080, 2_735]
    if [stage['sessions'] for stage in report['stages']] != expected:
        raise SystemExit('The ordered funnel does not match the verified 92-day GA4 run.')
    if [sum(segment['stages'][i]['sessions'] for segment in report['segments'])
            for i in range(len(expected))] != expected:
        raise SystemExit('The observed segments do not reconcile to the overall funnel.')
    if report['quality']['input_rows'] != 834_387 or report['quality']['invalid_rows'] != 0:
        raise SystemExit('Unexpected number of observed or invalid funnel events.')
    if report['revenue']['checkout_abandoners'] != 2_345:
        raise SystemExit('Unexpected checkout abandonment total.')
    revenue = report['revenue']
    if revenue['orders'] is not None or revenue['actual_revenue_usd'] is not None:
        raise SystemExit('Unobserved transaction IDs and USD amounts must remain unknown.')
    if revenue['coverage'] != {
        'eligible_purchase_events': 3_044,
        'events_with_transaction_id': 0,
        'events_with_usd_amount': 0,
    }:
        raise SystemExit('Unexpected purchase-event coverage.')
    if (report['revenue']['average_order_value_usd'] is not None or
            any(scenario['estimated_revenue_usd'] is not None for scenario in report['revenue']['scenarios'])):
        raise SystemExit('The observed export does not support dollar estimates.')
    if report['source']['display'] != 'Observed GA4 data · 92 days':
        raise SystemExit('The default dashboard must identify its observed source.')
    print('Verified 834,387 events, 354,857 sessions, 2,345 checkout drop-offs and missing USD coverage.')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
