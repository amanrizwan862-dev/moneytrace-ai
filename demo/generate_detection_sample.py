"""Create a deterministic synthetic transaction CSV for demonstrating detection."""

import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path


def build_sample(path: Path):
    start = datetime(2026, 1, 1, 9, tzinfo=timezone.utc)
    records = []

    def add(moment, sender, receiver, amount, label=False, currency="USD"):
        records.append((moment, sender, receiver, amount, currency, int(label)))

    for day in range(48):
        moment = start + timedelta(days=day)
        add(moment, "SHOP-01", "SUPPLIER-02", 95 + (day * 7) % 20)
        add(moment + timedelta(hours=2), "PAYROLL-03", f"STAFF-{day % 7:02}", 400 + day % 6)
        if day % 5 == 4:
            add(moment + timedelta(hours=4), "SHOP-01", "REVIEW-04", 1000 + day * 9, True)
        if day % 3 == 0:
            add(moment + timedelta(hours=6), "PAYROLL-03", "SUPPLIER-02", 80 + day, currency="EUR")

    for offset in range(5):
        add(start + timedelta(days=5 + offset), "REPEAT-10", "RETAIL-11", 100)
    moment = start + timedelta(days=40)
    for offset in range(3):
        add(moment + timedelta(minutes=4 * offset), "REPEAT-10", "RETAIL-11", 80, True)
    for offset in range(6):
        add(moment + timedelta(hours=2, minutes=offset), "BURST-20", f"BURST-TO-{offset}", 35, True)
    add(moment + timedelta(hours=4), "CYCLE-31", "CYCLE-32", 785, True)
    add(moment + timedelta(hours=4, minutes=6), "CYCLE-32", "CYCLE-33", 780, True)
    add(moment + timedelta(hours=4, minutes=12), "CYCLE-33", "CYCLE-31", 775, True)

    with path.open("w", newline="", encoding="utf-8") as target:
        writer = csv.writer(target)
        writer.writerow(("transaction_id", "timestamp", "sender_account", "receiver_account", "amount", "currency", "transaction_type", "label"))
        for index, (moment, sender, receiver, amount, currency, label) in enumerate(sorted(records), start=1):
            writer.writerow((f"SYN-{index:04}", moment.isoformat(), sender, receiver, amount, currency, "transfer", label))
    return len(records)


if __name__ == "__main__":
    target = Path(__file__).with_name("synthetic-detection-sample.csv")
    print(f"Wrote {build_sample(target)} synthetic transactions to {target.name}")
