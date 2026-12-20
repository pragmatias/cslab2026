"""Shape of the generated dataset: the volumes and group sizes set in dbt/scripts/generate_data.py."""
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

import truth

RAW = truth.RAW_DIR


def test_manifest_matches_files():
    manifest = json.loads((RAW / "MANIFEST.json").read_text(encoding="utf-8"))
    assert manifest["seed"] == 42
    for name, entry in manifest["files"].items():
        assert hashlib.sha256((RAW / f"{name}.csv").read_bytes()).hexdigest() == entry["sha256"], name
    assert {n: e["rows"] for n, e in manifest["files"].items()} == {
        "customers": 50_000, "products": 300, "orders": 150_000, "order_items": 340_000, "payments": 195_000}


def test_group_sizes():
    with (RAW / "orders.csv").open(encoding="utf-8") as fh:
        orders = list(csv.DictReader(fh))
    status = Counter(o["status"] for o in orders)
    assert status["cancelled"] == 7_500 and status["refunded"] == 6_000 and status["partial_refund"] == 12_000
    assert sum(o["is_internal_test"] == "true" for o in orders) == 1_500
    with (RAW / "payments.csv").open(encoding="utf-8") as fh:
        per_order = Counter(p["order_id"] for p in csv.DictReader(fh))
    assert Counter(per_order.values()) == {1: 90_000, 2: 52_500}
