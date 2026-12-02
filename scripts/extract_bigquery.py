"""Run the official GA4 sample extraction with an authenticated bq CLI."""

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
from datetime import date
from hashlib import file_digest, sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from generate_events import FIELDS


SCRIPT_DIRECTORY = Path(__file__).resolve().parent
SQL_PATH = SCRIPT_DIRECTORY / "export_ga4_funnel.sql"
LOCAL_DATA = SCRIPT_DIRECTORY.parent / "data" / "local"
START_DATE = date(2020, 11, 1)
END_DATE = date(2021, 1, 31)
LOCATION = "US"
MAX_ROWS = 5_000_000
MAX_BYTES_BILLED = 10 * 1024**3


def bq_command(executable, project, start_date, end_date, job_id):
    command = [
        executable, "--quiet=true", f"--project_id={project}", f"--location={LOCATION}",
    ]
    if job_id is not None:
        command += ["--format=csv", f"--job_id={job_id}"]
    command += [
        "query", "--use_legacy_sql=false",
        f"--maximum_bytes_billed={MAX_BYTES_BILLED}", f"--max_rows={MAX_ROWS}",
        f"--parameter=start_date:DATE:{start_date}", f"--parameter=end_date:DATE:{end_date}",
    ]
    if job_id is None:
        command.append("--dry_run=true")
    return command


def validate_export(path):
    with path.open(newline="", encoding="utf-8-sig") as stream:
        rows = csv.reader(stream, strict=True)
        if tuple(next(rows, ())) != FIELDS:
            raise ValueError("bq output did not have the canonical CSV header")
        row_count = 0
        for row_count, row in enumerate(rows, start=1):
            if len(row) != len(FIELDS):
                raise ValueError(f"bq output contains an incomplete column set at row {row_count}")
    if row_count >= MAX_ROWS:
        raise ValueError("bq output reached the row limit. Request a smaller date range.")
    return row_count


def extract(command, sql, output, receipt):
    output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    job_id = receipt["job_id"]
    receipt_path = output.with_name(f"{output.name}.{job_id}.receipt.json")
    with TemporaryDirectory(prefix=".bigquery-", dir=output.parent) as temporary:
        csv_path = Path(temporary) / "events.csv"
        with csv_path.open("wb") as stream:
            subprocess.run(command, input=sql, stdout=stream, check=True)
        receipt["rows"] = validate_export(csv_path)
        with csv_path.open("rb") as stream:
            receipt["csv_sha256"] = file_digest(stream, "sha256").hexdigest()
        receipt_draft = Path(temporary) / "receipt.json"
        receipt_draft.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        csv_path.chmod(0o600)
        receipt_draft.chmod(0o600)
        csv_path.replace(output)
        receipt_draft.replace(receipt_path)
    return receipt_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bq", default="bq", help="Path to bq or bq.cmd, or a name available on PATH")
    parser.add_argument("--project", required=True, help="Authorized BigQuery project ID")
    parser.add_argument("--start-date", type=date.fromisoformat, default=START_DATE)
    parser.add_argument("--end-date", type=date.fromisoformat, default=END_DATE)
    parser.add_argument("--output", type=Path, default=LOCAL_DATA / "ga4_events.csv")
    parser.add_argument("--dry-run", action="store_true", help="Validate the SQL and print its bytes estimate")
    options = parser.parse_args()

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.:-]*", options.project):
        parser.error("--project must be a Google Cloud project identifier")
    if options.start_date > options.end_date:
        parser.error("--start-date must be on or before --end-date")
    executable = shutil.which(options.bq)
    if executable is None:
        parser.error("bq was not found. Pass the executable path using --bq.")
    # Portable SDKs keep gcloud next to bq. Let bq find that credential helper.
    os.environ['PATH'] = str(Path(executable).parent) + os.pathsep + os.environ.get('PATH', '')

    job_id = None if options.dry_run else f"checkout_compass_{uuid4().hex}"
    command = bq_command(executable, options.project, options.start_date, options.end_date, job_id)
    try:
        sql = SQL_PATH.read_bytes()
        if options.dry_run:
            subprocess.run(command, input=sql, check=True)
            return

        output = options.output.resolve()
        if output == LOCAL_DATA or not output.is_relative_to(LOCAL_DATA):
            parser.error("--output must be a file under the project's ignored data/local directory")
        receipt = {
            "project": options.project,
            "location": LOCATION,
            "job_id": job_id,
            "start_date": options.start_date.isoformat(),
            "end_date": options.end_date.isoformat(),
            "maximum_bytes_billed": MAX_BYTES_BILLED,
            "maximum_rows": MAX_ROWS,
            "sql_sha256": sha256(sql).hexdigest(),
            "csv_filename": output.name,
        }
        print(f"BigQuery job {options.project}:{LOCATION}.{job_id}", flush=True)
        receipt_path = extract(command, sql, output, receipt)
    except subprocess.CalledProcessError as error:
        parser.exit(1, f"bq exited with status {error.returncode}.\n")
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"BigQuery extraction failed: {error}\n")

    print(f"Wrote {receipt['rows']:,} events to {output}.")
    print(f"Wrote job receipt to {receipt_path}.")


if __name__ == "__main__":
    main()
