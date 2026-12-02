# Event data

## Current direct BigQuery extract

The primary dashboard uses an executed query against `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`. The source profile covers 4,295,584 events across 92 daily shards from November 1, 2020 through January 31, 2021. The canonical export contains 822,743 relevant events. It uses the first observed page view as landing, hashed session and transaction identities, and reported USD purchase amounts. [Google source documentation](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset)

The recorded run scanned 1,758,856,042 bytes. The [source profile](ga4_source_profile.json), [aggregate result](ga4_official_aggregate.json), and [sanitized extraction receipt](ga4_extraction_receipt.json) contain measured counts and checksums. The [reproduction guide](bigquery.md) describes authenticated extraction and its scan limits. Raw events and local Google credentials stay in ignored directories.

## Earlier 92-day mirror

The earlier dashboard processed a mirror of Google's obfuscated Merchandise Store sample for November 1, 2020 through January 31, 2021. The [mirror author's pinned extraction notes](https://github.com/ViacheslavPomazan/GA4_Conversion_Funnel-PowerBI_Tableau_and_BigQuery_project/blob/cc93436ab9d14ddf7402d712945441620129c561/README.md) identify the underlying BigQuery tables, filters, and author-hosted download. [Google's source documentation](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset) describes the data's obfuscation and access requirements.

| Item | Verified value |
| --- | --- |
| Raw file | 141,490,303 bytes, 867,307 records, 92 UTC dates |
| Raw SHA-256 | `4ce499c70639bf5c9bd8ec0f9f88b46bcb408eadc67f9209ceb3fa37193a57e9` |
| Canonical events | 834,387 valid records |
| Canonical SHA-256 | `429bd8117e426b23b9d8f90311212fa6eccb11b0d79eefa49c2298390e01d953` |
| Excluded event types | 19,305 `add_shipping_info` and 13,615 `add_payment_info` |

Download the [author-linked CSV](https://drive.usercontent.google.com/download?id=1de58cEZOWrLjjCqQTtMt2_MUJfmkAgas&export=download&confirm=t) to `data/local/ga4_92day_source.csv` and verify the raw checksum before use. This repository publishes the adapter and aggregate results. Keep both downloaded and normalized rows in the ignored local directory. The mirror repository declares no license for redistributing its data.

```sh
python scripts/normalize_ga4_92day.py --input data/local/ga4_92day_source.csv --output data/local/ga4_92day_events.csv
python -m funnel_analysis run --input data/local/ga4_92day_events.csv --output output/observed-92day
```

Session start supplies the landing step because the extract omits page views. Channel comes from first-user acquisition, and the canonical adapter excludes earlier-stage credit when two distinct stage types share an unresolved timestamp. Of the recorded purchase events, 3,044 followed a qualifying checkout and 2,535 lacked prior ordered checkout. Transaction IDs, USD amounts, and cart totals are unavailable in this export. Use the BigQuery extract below when those fields are required.

## Synthetic demo

From the project root, run `python scripts/generate_events.py`. The standard-library generator writes `data/local/synthetic_events.csv` using seed `20261202` and builds 12,000 fictional sessions. Session starts span 91 days beginning September 1, 2025 in UTC. Pass `--output`, `--seed`, `--sessions`, `--start-date`, or `--days` to change those defaults. All event identifiers and money amounts are generated. The mobile and acquisition-channel differences are part of the simulation design.

## Google Merchandise Store mirror used in the dashboard

The initial 30-day verification used an independently published November 2020 CSV extract from Google's obfuscated GA4 sample. The mirror contains `session_start`, `view_item`, `add_to_cart`, `begin_checkout`, and `purchase`. The normalization script uses recorded `session_start` events as a landing proxy. It hashes pseudo-user and session identifiers and omits country, city, and operating system. For equal timestamps, later stages sort first so a timestamp tie does not count as evidence of ordered progression. [Pinned extract and source repository](https://github.com/ross-bi/02_Ecommerce_Customer_Journey/blob/bc51f18ea40e3953f34c08d83382cc9ca4670600/data/raw_ga4_events.csv)

The mirror contains purchase revenue in source currency and omits both currency and USD revenue. It also lacks transaction identifiers and cart values. The adapter leaves `revenue_usd`, `transaction_id`, and `cart_value_usd` blank. Real-data results support session funnel metrics, including observed purchase progression. Verified order counts, USD revenue, average order value, and cart-value estimates are unavailable for this extract. Channel is grouped from first-user acquisition. [Mirror extraction SQL and source fields](https://github.com/ross-bi/02_Ecommerce_Customer_Journey/blob/bc51f18ea40e3953f34c08d83382cc9ca4670600/README.md)

The mirror repository's MIT license covers software and documentation. It does not explicitly grant separate rights to redistribute Google's data. The dashboard publishes aggregate counts computed by this project's pipeline. Raw and normalized mirror records remain in the ignored `data/local/` directory. [Mirror license](https://github.com/ross-bi/02_Ecommerce_Customer_Journey/blob/bc51f18ea40e3953f34c08d83382cc9ca4670600/LICENSE), [Google source and access](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset)

From the project root, download the pinned 37,413,480-byte file to `data/local/raw_ga4_events.csv`. Its SHA-256 is `27c2678d6f75eadc541524400c88aee54c15c0ddd9525b33afd6a2b7eaa04d22`. The commands below reproduce the aggregate report after the project's dependencies are installed.

```sh
mkdir -p data/local
curl --fail --location --output data/local/raw_ga4_events.csv https://raw.githubusercontent.com/ross-bi/02_Ecommerce_Customer_Journey/bc51f18ea40e3953f34c08d83382cc9ca4670600/data/raw_ga4_events.csv
python scripts/normalize_ga4_mirror.py
python -m funnel_analysis run --input data/local/ga4_mirror_events.csv --output data/local/ga4-mirror-report
```

## Official Google BigQuery export

Google publishes 92 daily tables of obfuscated GA4 events from November 1, 2020 through January 31, 2021. The sample contains placeholders and some internal inconsistencies. Google documents access through an existing Google Cloud project with the BigQuery API enabled, including BigQuery Sandbox. Keep any extracted event rows under `data/local/` and check the dataset's applicable terms before redistributing them. The project distributes the extraction query and its own fictional fixture. [Google dataset and access requirements](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset)

With an authorized project in the BigQuery web console, open `scripts/export_ga4_funnel.sql` in a query tab. Set `start_date` and `end_date` in the query settings as named `DATE` parameters. The dates select inclusive daily shards. Run the query, then save the CSV to `data/local/ga4_events.csv`. Use the full source date range for the full sample. The first or last session at a shard boundary may start or finish outside the export. [Google parameterized query instructions](https://docs.cloud.google.com/bigquery/docs/parameterized-queries)

The equivalent Google Cloud CLI command in Bash is shown below. Replace `PROJECT_ID` with your existing authorized project identifier. The example selects one week for an initial run. [Google CLI reference](https://docs.cloud.google.com/bigquery/docs/reference/bq-cli-reference)

```sh
mkdir -p data/local
bq --quiet --project_id=PROJECT_ID --location=US --format=csv query \
  --use_legacy_sql=false --max_rows=10000000 \
  --parameter=start_date:DATE:2021-01-01 --parameter=end_date:DATE:2021-01-07 \
  < scripts/export_ga4_funnel.sql > data/local/ga4_events.csv
```

### Extraction semantics

- `landing` is the first observed `page_view` per GA4 session within the selected shards. The remaining four stages use their recorded GA4 event names. A session can lack a landing or another stage. Events can share a timestamp, and the sample has limited fields for resolving ties. [Google GA4 export examples](https://developers.google.com/analytics/bigquery/basic-queries)
- `session_id` hashes the GA4 pseudo-user identifier together with `ga_session_id`. Rows with missing or placeholder user identifiers, missing session IDs, or invalid timestamps are dropped. The query hashes user and transaction identifiers and collapses identical projected events. [GA4 export schema](https://support.google.com/analytics/answer/7029846)
- `channel` groups the recorded **first-user acquisition** source and medium. This dimension can differ from a later session's own referrer. Unclassified known media are `Other` and missing values are `Unknown`. Device categories come from the event. [GA4 export schema](https://support.google.com/analytics/answer/7029846)
- `revenue_usd` is the reported event-level ecommerce purchase revenue in USD. `cart_value_usd` is the observed checkout value in USD, when available. Cart additions report only the items added in that action, so the extract leaves cart value empty before checkout. Any estimate that uses observed cart values covers a subset of abandoned baskets. [GA4 ecommerce event definitions](https://developers.google.com/analytics/devguides/collection/protocol/ga4/reference/events)

The direct BigQuery query has been executed. Its measured profile, aggregate report, and receipt are linked above.
