# Extract the official GA4 sample

Use an authenticated Google Cloud CLI and an authorized BigQuery project with the API enabled. The source is Google's obfuscated Merchandise Store sample. The default extract reads its 92 daily tables from November 1, 2020 through January 31, 2021. [Google sample dataset and prerequisites](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset)

From the project root, replace `PROJECT_ID` with your project and first validate the SQL and its scan estimate. `--bq` defaults to `bq` on `PATH`. On Windows you can pass the full path to `bq.cmd`, in quotes if it contains spaces.

```text
python scripts/extract_bigquery.py --project PROJECT_ID --dry-run
python scripts/extract_bigquery.py --project PROJECT_ID
python -m funnel_analysis run --input data/local/ga4_events.csv --output output/observed-bigquery
```

`--start-date` and `--end-date` select inclusive table dates in `YYYY-MM-DD` form. The query uses the `US` location and caps billed bytes at 10 GiB. If the CSV reaches the 5,000,000-row CLI limit, the runner rejects it because the result could have been truncated. The dry run creates no local files and reports the estimated bytes to process. [Google dry-run and query instructions](https://docs.cloud.google.com/bigquery/docs/running-queries), [BigQuery CLI flags](https://docs.cloud.google.com/bigquery/docs/reference/bq-cli-reference)

The runner checks the CSV header and row widths before replacing `data/local/ga4_events.csv`. `--output` accepts a different path within the project's ignored `data/local/` directory. Each successful run writes a job-specific receipt next to the CSV with its job ID, date range, row count, and SHA-256 checksums for the SQL and CSV. Verify the CSV hash when comparing a rerun against a prior receipt. Use the fully qualified job ID printed by the runner to locate the job in BigQuery history. Keep the extracted rows and receipts local. [Google job history instructions](https://docs.cloud.google.com/bigquery/docs/managing-jobs)

## How to read the extract

- Landing is the first observed `page_view` in the selected shards for each pair of GA4 pseudonymous user ID and `ga_session_id`. Sessions crossing the extraction boundary can be incomplete. The `occurred_at` field uses GA4's received timestamp in UTC at microsecond precision. Stages with tied timestamps give no evidence of order, and the historical export lacks the newer batch-index fields. [GA4 session IDs](https://support.google.com/analytics/answer/9191807), [BigQuery export schema](https://support.google.com/analytics/answer/7029846), [Google sample query notes](https://developers.google.com/analytics/bigquery/basic-queries)
- `channel` groups GA4's first-user acquisition fields. A later session can enter from a different source. [BigQuery export schema](https://support.google.com/analytics/answer/7029846)
- `revenue_usd` uses reported ecommerce purchase revenue in USD. The query omits refunds and hashes available transaction IDs for deduplication downstream. `cart_value_usd` is populated from reported checkout value in USD when available. It can be missing for abandoned carts that never reached checkout. Missing IDs and amounts are preserved as empty CSV fields. [BigQuery export schema](https://support.google.com/analytics/answer/7029846), [GA4 checkout event definition](https://developers.google.com/analytics/devguides/collection/protocol/ga4/reference/events#begin_checkout)
