"""Build an offline-friendly dashboard from an aggregate Checkout Compass report."""
import argparse
import json
import shutil
from pathlib import Path


SOURCES = {
    'demo': {
        'display': 'Fictional demo data',
        'description': 'Generated events for a reproducible demonstration. Counts illustrate the workflow and do not measure a real store.',
    },
    'ga4': {
        'display': 'Google GA4 sample data',
        'description': 'Official Google Merchandise Store sample, queried directly in BigQuery across 92 daily tables. The source contains 4,295,584 events. The model uses 822,743 funnel events and defines landing as the first observed page view. Google has obfuscated the sample.',
    },
    'ga4-mirror': {
        'display': 'Observed GA4 snapshot',
        'description': 'November 2020 obfuscated Google Merchandise Store events. Session start is the landing proxy. Revenue estimates require transaction IDs and USD amounts, which this export omits.',
    },
    'ga4-quarter': {
        'display': 'Observed GA4 data · 92 days',
        'description': 'Obfuscated Google Merchandise Store events from November 2020 through January 2021. Session start supplies the landing step. Transaction IDs and USD amounts were omitted from this export.',
    },
    'custom': {
        'display': 'User-provided event data',
        'description': 'Report generated from a user-provided event file. Review source rights before publishing.',
    },
}


def build(report_path: Path, output: Path, source: str, comparison=None) -> None:
    report = json.loads(report_path.read_text(encoding='utf-8'))
    if report.get('schema_version') != 1 or len(report.get('stages', [])) != 5:
        raise ValueError('expected an aggregate version 1 report with five ordered stages')
    report['source'] = SOURCES[source]
    if comparison:
        report['comparison'] = comparison
    payload = json.dumps(report, allow_nan=False, ensure_ascii=True, separators=(',', ':'))
    assets = Path(__file__).resolve().parents[1] / 'site'
    output.mkdir(parents=True, exist_ok=True)
    for name in ('index.html', 'style.css', 'app.js', 'rollup.js'):
        shutil.copyfile(assets / name, output / name)
    (output / 'summary.json').write_text(payload + '\n', encoding='utf-8')
    (output / 'report-data.js').write_text(
        f'globalThis.checkoutCompassReport = {payload};\n', encoding='utf-8',
    )
    print(f'Dashboard built at {output / "index.html"}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path('dist'))
    parser.add_argument('--source', required=True, choices=tuple(SOURCES))
    comparison = parser.add_mutually_exclusive_group()
    comparison.add_argument('--observed-report', type=Path, help='Optional November GA4 mirror aggregate')
    comparison.add_argument('--demo-report', type=Path, help='Optional fictional revenue scenarios alongside observed data')
    args = parser.parse_args()

    if args.demo_report:
        if args.source not in {'ga4', 'ga4-quarter', 'ga4-mirror'}:
            parser.error('--demo-report requires an observed GA4 source')
        to_demo = {'href': 'demo/index.html', 'label': 'View revenue scenario demo'}
        build(args.report, args.output, args.source, to_demo)
        build(args.report, args.output / 'observed', args.source, {**to_demo, 'href': '../demo/index.html'})
        build(args.demo_report, args.output / 'demo', 'demo',
              {'href': '../index.html', 'label': 'View the observed GA4 report'})
    elif args.observed_report:
        if args.source != 'demo':
            parser.error('--observed-report is only available alongside the fictional demo')
        build(args.report, args.output, args.source, {'href': 'observed/', 'label': 'View observed GA4 snapshot'})
        build(args.observed_report, args.output / 'observed', 'ga4-mirror',
              {'href': '../', 'label': 'View fictional revenue demo'})
    else:
        build(args.report, args.output, args.source)


if __name__ == '__main__':
    main()
