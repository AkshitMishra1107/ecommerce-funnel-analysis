"""Verify the official BigQuery snapshot and its published financial coverage."""
import json
import sys
from pathlib import Path


def main(path: Path) -> None:
    report = json.loads(path.read_text(encoding='utf-8'))
    expected = [333_683, 75_762, 14_168, 5_130, 2_752]
    if [stage['sessions'] for stage in report['stages']] != expected:
        raise SystemExit('The ordered funnel does not match the verified 92-day GA4 run.')
    if [sum(segment['stages'][i]['sessions'] for segment in report['segments'])
            for i in range(len(expected))] != expected:
        raise SystemExit('The observed segments do not reconcile to the overall funnel.')
    if report['quality']['input_rows'] != 822_743 or report['quality']['invalid_rows'] != 0:
        raise SystemExit('Unexpected number of observed or invalid funnel events.')
    if report['revenue']['checkout_abandoners'] != 2_378:
        raise SystemExit('Unexpected checkout abandonment total.')
    revenue = report['revenue']
    if revenue['orders'] != 2_721 or revenue['actual_revenue_usd'] != 195_658:
        raise SystemExit('Unexpected observed transaction total or reported USD revenue.')
    if revenue['coverage'] != {
        'eligible_purchase_events': 3_063,
        'events_with_transaction_id': 2_763,
        'events_with_usd_amount': 3_063,
    }:
        raise SystemExit('Unexpected purchase-event coverage.')
    if revenue['scenarios'][1]['estimated_revenue_usd'] != 17_099.4:
        raise SystemExit('The 10% recovery scenario differs from the audited snapshot.')
    if report['quality']['sessions_with_tied_funnel_stages'] != 9_521:
        raise SystemExit('The tied-stage timestamp diagnostic differs from the audited snapshot.')
    if report['source']['display'] != 'Google GA4 sample data':
        raise SystemExit('The default dashboard must identify its observed source.')
    print('Verified 822,743 modeled events, 2,721 unique orders and $195,658 reported USD revenue.')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
