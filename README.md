# Checkout Compass

An end-to-end e-commerce funnel and drop-off analysis built with **Python, DuckDB SQL, and JavaScript**. Follow each session from its first landing to purchase, find where the most sessions leave, and estimate the revenue that checkout recovery could generate.

**[Explore the observed GA4 funnel](https://akshitmishra1107.github.io/ecommerce-funnel-analysis/)** · **[Try the fictional revenue scenarios](https://akshitmishra1107.github.io/ecommerce-funnel-analysis/demo/)**

## Observed funnel · 92 days

The primary dashboard uses **834,387 observed funnel events** from an export of Google's obfuscated Merchandise Store sample spanning **November 1, 2020 through January 31, 2021**. The source contained 867,307 events, including 32,920 shipping and payment events outside the five-stage funnel.

| Ordered stage | Sessions |
| --- | ---: |
| Session start (landing proxy) | 354,857 |
| Product view | 74,974 |
| Add to cart | 14,043 |
| Begin checkout | 5,080 |
| Purchase | 2,735 |

**2,345 checkout sessions (46.2%)** stopped before an ordered purchase. **0.77%** of starting sessions reached purchase through the full recorded path. Orders that skipped a recorded stage are excluded from ordered conversion. The source omits transaction identifiers and USD values. The observed dashboard therefore reports drop-offs and models recovered order counts. The fictional demo shows how verified amounts would support dollar estimates. [Source and reproduction](data/README.md)

## Demo findings

The published demo uses **12,000 fictional sessions** and 32,841 generated events. The ordered counts are reproducible with the default fixture seed.

| Stage | Sessions | Share of landing |
| --- | ---: | ---: |
| Landing | 12,000 | 100.0% |
| Product view | 8,623 | 71.9% |
| Add to cart | 2,912 | 24.3% |
| Begin checkout | 1,590 | 13.3% |
| Purchase | 772 | 6.4% |

- **Largest drop-off.** Product view to add to cart lost 5,711 sessions, or 66.2% of product-view sessions.
- **Checkout.** 818 sessions entered checkout and had no qualifying purchase, a 51.4% drop-off. Fictional mobile checkout completion was 40.9% versus 60.7% on desktop.
- **Recovery.** A 10% recovery assumption implies 81.8 expected orders and **$5,296.95** in estimated gross revenue. The 5% and 20% scenarios are $2,648.48 and $10,593.91. These figures depend on the assumed conversion and observed average order value.

## Run locally

With Python 3.11 or newer, set up a virtual environment, then run from the repository root.

```sh
python -m pip install .
python scripts/generate_events.py --output data/local/synthetic_events.csv
python -m funnel_analysis run --input data/local/synthetic_events.csv --output output/demo
python scripts/build_site.py --report data/ga4_quarter_aggregate.json --source ga4-quarter --demo-report output/demo/summary.json
```

Open `dist/index.html` or serve the folder with `python -m http.server 4173 --directory dist`. The dashboard filters by channel and device, shows stage-level losses, switches recovery assumptions, and downloads the aggregate report. The CLI also writes funnel, segment, and scenario CSVs.

## Method and data

- **Closed session funnel.** The first landing begins the sequence. Each later stage must follow the previous stage in the same user-session pair, ordered by UTC timestamp and then event ID. Stage conversion uses the landing count. Step drop-off uses the previous stage count.
- **Segmentation.** The first landing supplies the channel and device. A report row counts a session, so a returning shopper can contribute multiple sessions.
- **Revenue.** Purchase events qualify only after ordered checkout. Revenue counts global unique transaction IDs and uses known USD amounts. Orders with missing amounts are excluded from average order value. The JSON reports missing identifiers or amounts as `null` and includes coverage counts overall and by segment. Recovery estimates model recovered purchase sessions, assuming one order per recovered session at the observed order average. The `expected_orders` field is retained as an alias for that assumption. Currency estimates round half up once to the nearest cent.
- **Sources.** [Data documentation](data/README.md) covers the two observed GA4 exports, the canonical CSV, the fictional generator, and official BigQuery extraction with verified USD order fields. The site publishes aggregates only.

The SQL lives in [`funnel_analysis/funnel.sql`](funnel_analysis/funnel.sql). The Python package validates the contract, executes DuckDB, and exports aggregates. GitHub Actions runs tests, reproduces the default demo, reconciles the aggregate totals, and publishes the dashboard.

```sh
python -m unittest discover -s tests -v
node --test tests/dashboard.test.cjs
python scripts/check_demo.py dist/demo/summary.json
python scripts/check_observed.py dist/summary.json
```
