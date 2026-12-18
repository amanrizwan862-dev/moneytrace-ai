"""Evaluate a bounded chronological slice of the published IBM HI-Small CSV.

The publisher link and CDLA-Sharing-1.0 license are documented in
docs/research-evaluation.md. Only derived aggregate metrics are written outside
the ignored data directory.
"""

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from itertools import islice
from pathlib import Path

import httpx


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.analysis.contracts import DetectionConfig, Transfer
from app.analysis.engine import analyze


SOURCE = (
    "https://www.kaggle.com/api/v1/datasets/download/"
    "ealtman2019/ibm-transactions-for-anti-money-laundering-aml/HI-Small_Trans.csv"
)
BYTE_LIMIT = 8 * 1024 * 1024
ROW_LIMIT = 45_000
PUBLISHER_BYTES = 475_664_283


def download_range(offset=0, limit=BYTE_LIMIT):
    options = {"Range": f"bytes={offset}-{offset + limit - 1}", "Accept-Encoding": "identity"}
    with httpx.stream("GET", SOURCE, headers=options, timeout=60, follow_redirects=True) as response:
        response.raise_for_status()
        content_range = response.headers.get("Content-Range", "")
        if response.status_code != 206 or not re.fullmatch(rf"bytes {offset}-\d+/{PUBLISHER_BYTES}", content_range):
            raise RuntimeError("The publisher did not return a bounded CSV range.")
        data = bytearray()
        for chunk in response.iter_bytes():
            if len(data) + len(chunk) > limit:
                raise RuntimeError("The research download exceeded its byte limit.")
            data.extend(chunk)
    return bytes(data)


def download_cohort(offset, prefix_cache):
    data = download_range(offset)
    if offset:
        header = prefix_cache.read_bytes().split(b"\n", 1)[0] if prefix_cache.exists() else download_range(0, 4096).split(b"\n", 1)[0]
        data = header + b"\n" + data.split(b"\n", 1)[1]
    return data.rsplit(b"\n", 1)[0] + b"\n"


def parse(content):
    rows = csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline=""))
    if rows.fieldnames and rows.fieldnames[:5] == ["Timestamp", "From Bank", "Account", "To Bank", "Account"]:
        rows.fieldnames[4] = "Account.1"
    required = {"Timestamp", "From Bank", "Account", "To Bank", "Account.1", "Amount Paid", "Payment Currency", "Is Laundering"}
    if not required.issubset(rows.fieldnames or []):
        raise RuntimeError("The publisher response did not contain the expected HI-Small CSV header.")
    transfers = []
    exclusions = Counter()
    inspected = 0
    for index, row in enumerate(islice(rows, ROW_LIMIT), start=2):
        inspected += 1
        try:
            timestamp = datetime.fromisoformat(row["Timestamp"].strip().replace("/", "-"))
            timestamp = timestamp.replace(tzinfo=UTC) if timestamp.tzinfo is None else timestamp.astimezone(UTC)
            label = row["Is Laundering"].strip()
            if label not in {"0", "1"}:
                exclusions["invalid label"] += 1
                continue
            sender_bank, sender_id, receiver_bank, receiver_id = (
                row[key].strip() for key in ("From Bank", "Account", "To Bank", "Account.1")
            )
            currency = row["Payment Currency"].strip()
            if not all((sender_bank, sender_id, receiver_bank, receiver_id, currency)):
                exclusions["missing account or payment currency"] += 1
                continue
            amount = Decimal(row["Amount Paid"].strip())
            if not amount.is_finite() or amount <= 0 or amount >= 10**12:
                exclusions["invalid payment amount"] += 1
                continue
            units = amount * 1_000_000
            if units != units.to_integral_value():
                exclusions["payment precision beyond six decimals"] += 1
                continue
            transfers.append(Transfer(
                index, index, None, timestamp, f"{sender_bank}:{sender_id}", f"{receiver_bank}:{receiver_id}",
                int(units), format(amount, "f"), currency, label == "1",
            ))
        except (InvalidOperation, ValueError, AttributeError):
            exclusions["unreadable row"] += 1
    if inspected != ROW_LIMIT:
        raise RuntimeError(f"Expected {ROW_LIMIT:,} complete records, received {inspected:,}.")
    transfers.sort(key=lambda item: (item.when, item.source_row))
    return transfers, exclusions


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cached", action="store_true", help="Reuse the saved publisher CSV prefix without a network request.")
    parser.add_argument("--cohort", choices=("prefix", "quarter"), default="prefix")
    args = parser.parse_args()
    prefix_cache = ROOT / "data" / "research" / "IBM-HI-Small-prefix.csv"
    cache = prefix_cache.with_name(f"IBM-HI-Small-{args.cohort}.csv")
    offset = 0 if args.cohort == "prefix" else PUBLISHER_BYTES // 4
    if args.cached:
        content = cache.read_bytes()
    else:
        content = download_cohort(offset, prefix_cache)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(content)
    transfers, exclusions = parse(content)
    summary, _, _ = analyze(transfers, DetectionConfig())
    result = {
        "source": SOURCE, "license": "CDLA-Sharing-1.0", "cohort": args.cohort,
        "source_range_start_byte": offset, "source_size_bytes": PUBLISHER_BYTES,
        "prefix_sha256": hashlib.sha256(content).hexdigest(),
        "source_rows": ROW_LIMIT, "analyzed_rows": len(transfers), "excluded_reasons": dict(exclusions),
        "labeled_positive": sum(item.label is True for item in transfers),
        "window_start_utc_assumed": transfers[0].when.isoformat(),
        "window_end_utc_assumed": transfers[-1].when.isoformat(),
        "configuration": DetectionConfig().model_dump(),
        "operational_method_counts": summary["method_counts"],
        "evaluation": summary["evaluation"],
    }
    artifact = "research-evaluation-ibm.json" if args.cohort == "prefix" else "research-evaluation-ibm-quarter.json"
    destination = ROOT / "docs" / artifact
    destination.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "analyzed": result["analyzed_rows"], "positives": result["labeled_positive"],
        "excluded": result["excluded_reasons"], "evaluation": result["evaluation"],
    }))


if __name__ == "__main__":
    main()
