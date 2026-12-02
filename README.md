# Checkout Compass

An end-to-end e-commerce funnel and drop-off analysis built with **Python, DuckDB SQL, and JavaScript**. Follow each session from its first landing to purchase, find where the most sessions leave, and estimate the revenue that checkout recovery could generate.

**[Explore the observed GA4 funnel](https://akshitmishra1107.github.io/ecommerce-funnel-analysis/)** · **[Try the fictional revenue scenarios](https://akshitmishra1107.github.io/ecommerce-funnel-analysis/demo/)**

Read [Checkout Compass's implementation guide](docs/implementation-guide.md) for the complete data flow, source-file map, calculations, testing, deployment, and an interview walkthrough.

## Dashboard preview

![Checkout Compass showing the ordered funnel, checkout drop-off, observed revenue, and recovery assumptions](docs/images/checkout-funnel.jpg)

The official GA4 sample produces **333,683 landing sessions** and **2,378 recorded checkout exits** in the strict ordered funnel. The page separates reported purchase revenue from hypothetical recovery. The displayed **$17,099.40** is a 10% recovery scenario, not measured lost revenue. [Open the dashboard](https://akshitmishra1107.github.io/ecommerce-funnel-analysis/) · [Frontend review and capture notes](docs/frontend-review.md)

<details>
<summary>Overview and filtered phone layout</summary>

![Checkout Compass overview with source labeling, channel and device filters, and funnel indicators](docs/images/checkout-overview.jpg)

<img src="docs/images/checkout-mobile.jpg" alt="Checkout Compass at a 390-pixel phone viewport with the Mobile device filter selected, showing 132,606 landing sessions" width="320">

The phone capture has the **Mobile device filter** selected; its 132,606 landing sessions and $6,595.34 scenario therefore differ from the all-device report. Captured from the live dashboard on 2 December 2026. The historical source covers 1 November 2020 through 31 January 2021 and is Google's obfuscated sample.

</details>

## Official GA4 analysis · 92 days

The project profiles **4,295,584 source events** directly in Google's public BigQuery dataset for **November 1, 2020 through January 31, 2021**. The ordered model uses **822,743 relevant events** after selecting funnel stages, resolving session identities, deduplicating projected events, and retaining the first page view per session. Google's sample is obfuscated and can contain internal inconsistencies. [Official dataset documentation](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset)

| Ordered stage | Sessions |
| --- | ---: |
| First observed page view | 333,683 |
| Product view | 75,762 |
| Add to cart | 14,168 |
| Begin checkout | 5,130 |
| Purchase | 2,752 |

**2,378 checkout sessions (46.4%)** stopped before an ordered purchase. The model attributes **$195,658 in reported USD purchase revenue** to **2,721 unique, valued transaction IDs**. Their average order value is **$71.91**. At a hypothetical 10% recovery rate, 237.8 recovered purchase sessions would imply **$17,099.40** in additional reported revenue under the one-order-per-session assumption.

Of 3,063 purchase events following an ordered checkout, 300 lacked a transaction ID. Seven repeated transaction IDs had conflicting amounts, for which the model uses the earliest valid amount. **9,521 sessions** had different stages sharing a timestamp. The model treats these ties conservatively, and the dashboard exposes the diagnostic. These tracking and obfuscation effects should be reviewed before treating a recorded funnel exit as shopper abandonment. [Coverage report](data/ga4_official_aggregate.json) · [Source profile](data/ga4_source_profile.json)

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
python scripts/build_site.py --report data/ga4_official_aggregate.json --source ga4 --demo-report output/demo/summary.json
```

Open `dist/index.html` or serve the folder with `python -m http.server 4173 --directory dist`. The dashboard filters by channel and device, shows stage-level losses, switches recovery assumptions, and downloads the aggregate report. The CLI also writes funnel, segment, and scenario CSVs.

To reproduce the official data extraction, use an authenticated Google Cloud CLI with an authorized BigQuery project. The extractor validates the query with a dry run, bounds its scan, validates the canonical CSV, and writes a checksum receipt. The recorded extract processed 1,758,856,042 bytes. [BigQuery reproduction guide](data/bigquery.md) · [Extraction receipt](data/ga4_extraction_receipt.json)

```sh
python scripts/extract_bigquery.py --project PROJECT_ID --dry-run
python scripts/extract_bigquery.py --project PROJECT_ID
python -m funnel_analysis run --input data/local/ga4_events.csv --output output/observed-bigquery
```

## Method and data

- **Closed session funnel.** The first landing begins the sequence. Each later stage must follow the previous stage in the same user-session pair, ordered by UTC timestamp and then event ID. Stage conversion uses the landing count. Step drop-off uses the previous stage count.
- **Segmentation.** The first landing supplies the channel and device. A report row counts a session, so a returning shopper can contribute multiple sessions.
- **Revenue.** Purchase events qualify only after ordered checkout. Revenue counts global unique transaction IDs and uses known USD amounts. Orders with missing amounts are excluded from average order value. The JSON reports missing identifiers or amounts as `null` and includes coverage counts overall and by segment. Recovery estimates model recovered purchase sessions, assuming one order per recovered session at the observed order average. The `expected_orders` field is retained as an alias for that assumption. Currency estimates round half up once to the nearest cent.
- **Sources.** The primary dashboard uses the direct BigQuery extract with USD order fields. [Data documentation](data/README.md) also records the earlier mirrors and the fictional regression fixture. The site publishes aggregates only.

The SQL lives in [`funnel_analysis/funnel.sql`](funnel_analysis/funnel.sql). The Python package validates the contract, executes DuckDB, and exports aggregates. GitHub Actions runs tests, reproduces the default demo, reconciles the aggregate totals, and publishes the dashboard.

```sh
python -m unittest discover -s tests -v
node --test tests/dashboard.test.cjs
python scripts/check_demo.py dist/demo/summary.json
python scripts/check_observed.py dist/summary.json
```
