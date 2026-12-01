# Checkout Compass

An end-to-end e-commerce funnel and drop-off analysis built with **Python, DuckDB SQL, and JavaScript**. Follow each session from its first landing to purchase, find where the most sessions leave, and estimate the revenue that checkout recovery could generate.

**[Explore the interactive dashboard](https://akshitmishra1107.github.io/ecommerce-funnel-analysis/)** · **[Inspect the observed GA4 snapshot](https://akshitmishra1107.github.io/ecommerce-funnel-analysis/observed/)**

## Observed GA4 snapshot

The same pipeline processed **274,498 events** from a November 2020 export of Google's obfuscated Merchandise Store sample. It found 106,550 landing-proxy sessions, 25,196 product views, 2,044 cart additions, 818 checkout sessions, and 414 purchases with the full ordered sequence. The checkout-to-purchase step lost **404 sessions (49.4%)**. The export omits transaction identifiers and confirmed USD amounts, so this report displays event counts and leaves revenue estimates unavailable. The strict funnel counts the complete recorded path. Some sessions purchased without every earlier stage being observed. [Source and reproduction](data/README.md)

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
python scripts/build_site.py --report output/demo/summary.json --source demo --observed-report data/ga4_mirror_aggregate.json
```

Open `dist/index.html` or serve the folder with `python -m http.server 4173 --directory dist`. The dashboard filters by channel and device, shows stage-level losses, switches recovery assumptions, and downloads the aggregate report. The CLI also writes funnel, segment, and scenario CSVs.

## Method and data

- **Closed session funnel.** The first landing begins the sequence. Each later stage must follow the previous stage in the same user-session pair, ordered by UTC timestamp and then event ID. Stage conversion uses the landing count. Step drop-off uses the previous stage count.
- **Segmentation.** The first landing supplies the channel and device. A report row counts a session, so a returning shopper can contribute multiple sessions.
- **Revenue.** Purchase events qualify only after ordered checkout. Revenue counts global unique transaction IDs and uses known USD amounts. Orders with missing amounts are excluded from average order value. Recovery estimates apply the selected recovery rate to checkout abandoners and multiply by the observed order average. Recovered orders may have a different average value in practice.
- **Sources.** [Data documentation](data/README.md) covers the fictional generator, canonical CSV, November GA4 snapshot, and official Google Merchandise Store extract. The site publishes aggregates only.

The SQL lives in [`funnel_analysis/funnel.sql`](funnel_analysis/funnel.sql). The Python package validates the contract, executes DuckDB, and exports aggregates. GitHub Actions runs tests, reproduces the default demo, reconciles the aggregate totals, and publishes the dashboard.

```sh
python -m unittest discover -s tests -v
node --test tests/dashboard.test.cjs
python scripts/check_demo.py dist/summary.json
```
