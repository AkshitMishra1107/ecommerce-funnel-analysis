# Checkout Compass: implementation and handover

Prepared for **Akshit Mishra**, December 2, 2026 (IST). This guide describes **v1.1.0**, main commit `5820b9a`, and explains what was built, how its numbers are produced, and how to reproduce it. Start with the [project overview](../README.md), then follow the source links below.

## What this project does

Checkout Compass answers three business questions: where do shopping sessions stop progressing, which device/channel segments differ, and what might recovering some unfinished checkouts be worth? It combines a Python command line pipeline, DuckDB SQL, and a static JavaScript dashboard. A “session” is one visit; one shopper can make several visits. An “event” is one recorded action within a visit. An “order” is a transaction identified separately from the session.

The [live observed report](https://akshitmishra1107.github.io/ecommerce-funnel-analysis/) leads with Google's historical Merchandise Store sample. The [demo](https://akshitmishra1107.github.io/ecommerce-funnel-analysis/demo/) uses fictional data. Neither is a live store integration. The implementation moved from a reproducible simulation through third-party GA4 mirrors to a direct official BigQuery extraction with usable USD purchase fields.

## How data moves

```mermaid
flowchart TD
    A[Official GA4 daily tables] --> B[Profile all source events]
    A --> C[Export selected stages and first page view]
    C --> D[Private canonical CSV and extraction receipt]
    E[Fictional generator or historical mirror adapters] --> D
    D --> F[Python validation and DuckDB ordered funnel]
    F --> G[Aggregate JSON and CSV reports]
    G --> H[Static dashboard build]
    H --> I[Channel/device filters and recovery scenarios]
    H --> J[GitHub Pages after CI]
```

The [profile query](../scripts/profile_ga4_source.sql) counts the whole source. The [export query](../scripts/export_ga4_funnel.sql) creates a narrower analytical input. The [extractor](../scripts/extract_bigquery.py) executes that query and validates its CSV. The [Python package](../funnel_analysis/__init__.py) runs the [DuckDB model](../funnel_analysis/funnel.sql), and the [site builder](../scripts/build_site.py) packages aggregate results for the browser. Published pages contain aggregates, without raw event rows or cloud credentials.

## Why 4,295,584 events become 822,743

The [committed source profile](../data/ga4_source_profile.json) covers **92 daily shards, November 1, 2020–January 31, 2021**, containing **4,295,584 events of all types**. It includes 1,350,428 page views, 386,068 product views, 58,543 cart additions, 38,757 checkout events, and 5,692 purchase events. Other event types do not belong to this five-stage model.

The export selects `page_view`, `view_item`, `add_to_cart`, `begin_checkout`, and `purchase`; rejects missing/placeholder user identities, nonpositive session identifiers, and invalid timestamps; collapses identical projected event payloads; and retains only the first observed page view for each identified session. That page view becomes `landing`. Therefore **822,743 modeled events** is an intentional analytical subset, not the original source size. The profile does not separately itemize every intermediate exclusion, so do not invent a per-cause removal count.

“First observed” matters: a session crossing a date boundary can begin before the selected tables or finish afterward. Landing is a page-view definition in the current official export, rather than an assumption that every `session_start` is a page visit. The [extraction receipt](../data/ga4_extraction_receipt.json) and [data documentation](../data/README.md) record this distinction.

## The common CSV contract and ordering rules

Every adapter produces these ten columns, defined by [the generator's `FIELDS`](../scripts/generate_events.py) and [the package's required columns](../funnel_analysis/__init__.py):

| Column | Meaning |
| --- | --- |
| `event_id` | Deterministic action identifier used for deduplication and tie ordering |
| `user_id`, `session_id` | Shopper identity and visit identity; analyzed together |
| `occurred_at` | Parseable timestamp; official export uses UTC with six fractional digits |
| `event_name` | `landing`, `view_item`, `add_to_cart`, `begin_checkout`, or `purchase` |
| `channel`, `device` | Segment attributes; blanks become `Unknown` |
| `revenue_usd` | Purchase amount in confirmed USD; blank means unavailable |
| `transaction_id` | Order identity, separate from the action identity |
| `cart_value_usd` | Observed checkout value when supplied; not the recovery formula's input |

Official user and transaction identifiers are SHA-256 hashes. Its session hash includes both GA4 pseudo-user and `ga_session_id`, preventing two shoppers with the same numeric session ID from merging. DuckDB also partitions by the composite `(user_id, session_id)`. UTC microseconds preserve the source's timestamp precision. Channel groups **first-user acquisition** source/medium, which can differ from a later visit's actual referral source.

[The SQL](../funnel_analysis/funnel.sql) trims fields, validates required identities, parses finite timestamps, and rejects unsupported stages. Bad rows receive quality counters rather than funnel credit. Money must be a nonnegative decimal with at most two decimal places and fit `DECIMAL(18,2)`; an invalid amount does not discard an otherwise valid purchase event.

Repeated event IDs retain the earliest valid payload, with deterministic field tie-breaks independent of input-file order. Within a visit, events sort by timestamp and event ID. The generic analyzer accepts that supplied event-ID order; the official exporter and mirror adapters deliberately prefix IDs so **later stages sort before earlier stages at equal timestamps**. Thus simultaneous stages cannot manufacture proof of progression. The official report flags **9,521 sessions with distinct stages sharing a timestamp**; it does not discard every such session.

The closed funnel starts at the first landing and credits the first eligible occurrence of each subsequent stage. A checkout before a cart does not count, but a later checkout after the cart can count. A purchase without every prior ordered stage remains outside this funnel. Landing supplies cohort date, channel, and device, even when later events carry different attributes.

## Reading the observed results correctly

The [official aggregate](../data/ga4_official_aggregate.json) contains:

| Ordered stage | Sessions | Lost from previous stage | Previous-stage loss |
| --- | ---: | ---: | ---: |
| First page view | 333,683 | — | — |
| Product view | 75,762 | 257,921 | 77.3% |
| Add to cart | 14,168 | 61,594 | 81.3% |
| Begin checkout | 5,130 | 9,038 | 63.8% |
| Purchase | 2,752 | 2,378 | 46.4% |

Landing-to-product loses the most sessions in absolute terms. Product-to-cart has the largest proportional step loss. Purchase conversion is approximately **0.825% of landing sessions**. A stage's conversion rate divides by landing sessions; its drop-off rate divides the loss by the preceding stage. These denominators answer different questions.

There are 334,029 identified sessions in the modeled events, including 346 without an observed landing. The latter do not enter the closed funnel. Its 822,743 CSV rows have zero invalid rows and zero additional duplicate event rows at the analyzer stage; that does not establish perfect tracking in the original sample.

### Purchase events, sessions, orders, and revenue

Of 5,692 purchase events, **3,063 follow ordered checkout** and 2,629 do not. Those 3,063 actions occur in **2,752 purchase sessions**. They include **300 events missing transaction IDs**, leaving 2,763 identified transaction rows. Removing **42 repeated transaction rows** yields **2,721 globally unique orders** with valid amounts, totaling **$195,658 in reported USD revenue**.

Deduplication is global across sessions and segments. An order belongs to its earliest qualifying purchase's session, while a later retry can supply its earliest usable amount. **Seven transaction IDs have conflicting amounts**; the earliest valid amount wins and the conflict remains visible. Consequently sessions, actions, and orders are different measures, and segment order totals remain additive.

Missing values use `null`, displayed as a dash, rather than automatically becoming zero. A genuine free order can have a known $0 amount. A segment with qualifying purchases but no usable order identifiers has unknown orders/revenue. With partial coverage, totals describe the observed identifiable subset. All 3,063 qualifying events have usable USD amounts here, but the 300 unidentified events cannot safely become unique orders. These rules are implemented in [Python](../funnel_analysis/__init__.py), [SQL](../funnel_analysis/funnel.sql), and [browser rollups](../site/rollup.js).

### Recovery is a scenario

The formula is:

```text
abandoners = checkout sessions - purchase sessions
expected recovered purchase sessions = abandoners × assumed recovery rate
estimated revenue = expected sessions × (valued-order revenue / valued orders)
```

For 2,378 abandoners, the **5%, 10%, and 20%** assumptions imply 118.9, 237.8, and 475.6 expected recovered purchase sessions, worth **$8,549.70, $17,099.40, and $34,198.80**. Fractional sessions are expected values. The model assumes **one order per recovered purchase session** at the observed order average, approximately $71.91. `expected_orders` remains a compatibility alias for that assumption.

Python uses `Decimal` for calculation and rounds the final scenario once, half up to cents; it does not multiply a prematurely rounded $71.91. JavaScript sums cents and uses `BigInt` rational arithmetic for corresponding rounded displays. Filters recalculate rates from summed numerators and denominators rather than averaging percentages. None of these scenarios demonstrates a causal uplift, an implemented recovery campaign, or guaranteed revenue.

## Dashboard and file map

[The dashboard HTML](../site/index.html) provides labeled channel/device filters, selectable stage details, three recovery buttons, a segment table, source labeling, coverage, and expandable quality diagnostics. [The app](../site/app.js) updates these views; [rollup.js](../site/rollup.js) recalculates filtered aggregates. [The stylesheet](../site/style.css) supplies responsive layouts, visible focus, and phone-width behavior. “Download report” downloads the page's complete `summary.json`; selecting filters does **not** create a filtered download.

Other major files are:

- [`__main__.py`](../funnel_analysis/__main__.py): exposes `run --input --output` and readable failure messages. [`__init__.py`](../funnel_analysis/__init__.py): executes SQL and writes `summary.json`, `funnel.csv`, `segments.csv`, and `scenarios.csv` through temporary files.
- [`generate_events.py`](../scripts/generate_events.py): deterministic fictional fixture; [`normalize_ga4_mirror.py`](../scripts/normalize_ga4_mirror.py) and [`normalize_ga4_92day.py`](../scripts/normalize_ga4_92day.py): historical source adapters.
- [`check_demo.py`](../scripts/check_demo.py) and [`check_observed.py`](../scripts/check_observed.py): reconcile expected totals, segment sums, financial coverage, and source labels.
- [`pyproject.toml`](../pyproject.toml): Python package/version, bundled SQL, Python 3.11+, and pinned DuckDB 1.5.6. [`package.json`](../package.json)/[`package-lock.json`](../package-lock.json): pinned Playwright tooling; [`playwright.config.mjs`](../playwright.config.mjs): local server and browser settings.
- [`data/`](../data/README.md): official profile/receipt/aggregate plus retained [30-day](../data/ga4_mirror_aggregate.json) and [92-day mirror](../data/ga4_quarter_aggregate.json) aggregates. [`checks.yml`](../.github/workflows/checks.yml): validation and Pages deployment. [`.gitignore`](../.gitignore): excludes raw data, generated outputs, environments, and browser artifacts.

The older mirrors use `session_start` as landing because they omit page views; neither supplies verified transaction IDs and USD order amounts. Their results are not interchangeable with the current official report. The standard demo uses seed `20261202`, **12,000 fictional sessions**, and 32,841 events. Its counts are 12,000 → 8,623 → 2,912 → 1,590 → 772; its 818 abandoners and $5,296.95 ten-percent scenario are synthetic. Mobile/channel differences were designed into that simulation.

## Reproduce locally

Run from the repository root. On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install .
python scripts/generate_events.py --output data/local/synthetic_events.csv
python -m funnel_analysis run --input data/local/synthetic_events.csv --output output/demo
python scripts/build_site.py --report data/ga4_official_aggregate.json --source ga4 --demo-report output/demo/summary.json
python -m http.server 4173 --directory dist
```

Open `http://localhost:4173/`; stop the server with Ctrl+C. The generator also accepts `--sessions`, `--seed`, `--start-date`, and `--days`; changing defaults changes fixture expectations. The builder accepts `--output` and explicit source labels; it writes embedded `report-data.js` as well as downloadable JSON, enabling offline opening.

### Reproduce the official BigQuery extraction

Use an authenticated Google Cloud CLI, your own authorized project, and an enabled BigQuery API. `PROJECT_ID` below is a placeholder. Follow the [detailed extraction guide](../data/bigquery.md):

```powershell
python scripts/extract_bigquery.py --project PROJECT_ID --dry-run
python scripts/extract_bigquery.py --project PROJECT_ID --start-date 2020-11-01 --end-date 2021-01-31
python -m funnel_analysis run --input data/local/ga4_events.csv --output output/observed-bigquery
python scripts/build_site.py --report output/observed-bigquery/summary.json --source ga4 --demo-report output/demo/summary.json
```

`--bq` selects a quoted `bq.cmd` executable path when necessary. `--output` must remain inside ignored `data/local/`. Dates are inclusive and must be ordered. The runner uses `US`, caps billing at **10 GiB**, and rejects CSVs reaching its **5,000,000-row** limit rather than accepting possible truncation. Dry run validates SQL and reports estimated bytes without creating files. Actual extraction checks the exact header and row widths before replacement and writes a job-specific receipt.

To reproduce the independent source profile, run the profile SQL with the same dates:

```powershell
Get-Content -Raw scripts/profile_ga4_source.sql | bq --quiet --project_id=PROJECT_ID --location=US --format=json query --use_legacy_sql=false --maximum_bytes_billed=10737418240 --parameter=start_date:DATE:2020-11-01 --parameter=end_date:DATE:2021-01-31
```

The recorded export processed **1,758,856,042 bytes** and wrote a 211,424,721-byte CSV. Its [sanitized receipt](../data/ga4_extraction_receipt.json) records export-SQL SHA-256 `add55fe1a65bbed87155e30e23f25e28cc6bffb012325f61337ddaf0b10ba5a1` and CSV SHA-256 `1a72a7c0da298e8111e93b988fd1e9152e1a1ba8b0917de647a5d670ea16aee0`. Compare hashes before claiming an identical reproduction. Raw CSVs and job receipts remain private and ignored; public receipts omit identifying cloud metadata.

## Verification and delivery

After building, run:

```powershell
python -m unittest discover -s tests -v
node --check site/app.js
node --test tests/dashboard.test.cjs
python scripts/check_demo.py dist/demo/summary.json
python scripts/check_observed.py dist/summary.json
npm ci --ignore-scripts
npx playwright install chromium
npm run test:browser
```

The **10 [Python tests](../tests/test_funnel.py)** cover ordered/composite sessions, retries and deduplication, cross-segment attribution, unknown versus zero money, rounding, invalid input, empty cohorts, missing columns, and actual CLI exports. The **5 [JavaScript tests](../tests/dashboard.test.cjs)** protect weighted rollups, empty filters, half-up currency, missing coverage, and known zero segment totals. The **3 [browser tests](../tests/browser/dashboard.spec.mjs)** exercise scenario/stage controls, filtering/download at 375-pixel width, and official totals/source navigation. These are useful behavioral checks, not proof that every tracking issue is resolved.

[CI](../.github/workflows/checks.yml) additionally checks packaged SQL outside the checkout, extractor help, reproducible generation, and aggregate reconciliation. It uses hosted Chrome via `CHECKOUT_COMPASS_BROWSER_CHANNEL=chrome`. Only a successful main check permits Pages deployment; PRs validate without deploying. Repository protection requires the stable `check` context with strict up-to-date checks, PR-based changes, resolved conversations, and linear squash history; administrators are covered and zero approving reviews are configured.

The revenue-coverage/rounding work is [PR #2](https://github.com/AkshitMishra1107/ecommerce-funnel-analysis/pull/2). Official extraction and observed revenue shipped through [PR #3](https://github.com/AkshitMishra1107/ecommerce-funnel-analysis/pull/3), squash-merged as `5820b9a`. [This successful Actions run](https://github.com/AkshitMishra1107/ecommerce-funnel-analysis/actions/runs/46828757414) checks and deploys that same main commit; [v1.1.0](https://github.com/AkshitMishra1107/ecommerce-funnel-analysis/releases/tag/v1.1.0) is the release.

## Cleanup, limitations, and explaining your work

Cleanup removed four obsolete mirror/intermediate CSVs, a duplicate profile JSON, old observed output reports, and the temporary portable cloud SDK after extraction. It retained the official private CSV and job receipt, private credential configuration, fictional fixture, current `observed-bigquery`/`demo` outputs, and built `dist`. Historical adapters, provenance notes, and aggregate JSONs remain intentionally useful. These generated/local artifacts are covered by [ignore rules](../.gitignore), rather than distributed as source.

Limitations are concrete: the sample is old and obfuscated, timestamp ties lack definitive action order, missing identifiers constrain revenue coverage, boundary sessions can be incomplete, and acquisition segments are not session attribution. Refunds, profit, campaign costs, and causal effects are outside this model. Checkout cart values are only partial observations. Next improvements would add extraction-unit tests, richer source-to-export reconciliation, better order/amount reconciliation and modern event sequencing where available, and an experiment measuring real recovery results.

An interview explanation can sound natural: “I built Checkout Compass to trace an ordered shopping funnel. I profiled 4.3 million official GA4 sample events, modeled 822,743 relevant events with Python and DuckDB, and published a filterable dashboard. I separated purchase actions, sessions, and unique orders so retries and missing IDs did not inflate revenue. The 10% recovery figure is a transparent assumption, not measured uplift. CI checks the calculations and browser behavior before publishing.”

Possible resume bullets:

- Built a Python/DuckDB funnel pipeline over 92 days of official GA4 sample data, reporting ordered progression for 333,683 landing sessions.
- Reconciled 2,721 identifiable orders and $195,658 reported USD revenue with transaction deduplication, coverage diagnostics, and exact-cent recovery scenarios.
- Delivered a responsive JavaScript dashboard with channel/device filters, JSON export, automated calculation/browser checks, and GitHub Pages deployment.
