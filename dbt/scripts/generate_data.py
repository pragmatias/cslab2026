"""Deterministic e-commerce dataset of the cslab lab (Faker 40.69.0, seed 42).

Writes five CSV files to $CSLAB_RAW_DIR (default /data/raw) and a MANIFEST.json with
row counts and SHA-256 digests. Same seed, same versions: same bytes.

Volumes and asymmetries are set exactly, not drawn: 50,000 customers, 150,000 orders, 340,000 order lines, 195,000 payments,
35 % of orders with at least 2 lines AND at least 2 payments, 2 % of orders paid more
than 48 h after ordering. Cancelled orders (5 %) carry no payment: that is what makes
195,000 payments compatible with 35 % of orders paid twice (52,500 x 2 + 90,000 x 1).

Nothing here aims at a given metric value, but the baskets are not homogeneous, as in a real
shop: the quantity per line depends on the country (QTY_WEIGHTS), the acquisition channel
(referral +1 unit, paid_search single unit) and the end-of-November promotion (small impulse
baskets). Those three assumptions are the generator's, chosen before any measure: the size of the
drift of an average of ratios (examples/demo_1_3_average_of_averages.py, C25) is a consequence of them, not a finding about
real shops. Prices and refunds are drawn from fixed laws, and the tests read whatever comes out.
"""
import csv
import hashlib
import json
import os
import random
import uuid
from datetime import datetime, timedelta
from itertools import accumulate
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import faker
from faker import Faker

# region: parameters
SEED = 42
AS_OF = datetime(2026, 11, 30, 23, 59, 59)  # reference date of the 30/90-day windows, never now()
START = datetime(2025, 12, 1)                # 365 days of orders, up to AS_OF
N_CUSTOMERS, N_PRODUCTS = 50_000, 300
N_ORDERS, N_ITEMS, N_PAYMENTS = 150_000, 340_000, 195_000
N_CANCELLED = 7_500        # 5 %: no payment
N_MULTI = 52_500           # 35 %: >= 2 lines and exactly 2 payments
N_LATE = 3_000             # 2 %: first payment > 48 h after the order
N_REFUNDED = 6_000         # 4 %: every payment fully refunded
N_PARTIAL = 12_000         # 8 %: one partial refund, 1 % to 15 % of the items' gross revenue
N_INTERNAL = 1_500         # 1 %: internal test orders
COUNTRIES = {"FR": 0.40, "DE": 0.25, "ES": 0.20, "US": 0.15}
CHANNELS = {"organic": 0.50, "paid_search": 0.30, "referral": 0.20}
SLA_CODES = {"SLA-4H": 0.20, "SLA-24H": 0.50, "SLA-72H": 0.30}  # independent of country
QTY_WEIGHTS = {  # P(quantity = 1, 2, 3) per country: baskets are larger in the US, smaller in ES
    "FR": [0.70, 0.20, 0.10], "DE": [0.78, 0.16, 0.06], "ES": [0.92, 0.07, 0.01], "US": [0.30, 0.30, 0.40],
}
PROMO_QTY_WEIGHTS = [0.90, 0.09, 0.01]  # from 20 November: many small impulse orders
SHIPPING = {"FR": "4.90", "DE": "5.90", "ES": "5.90", "US": "12.90"}  # free from 100.00 of items
# endregion: parameters

CATEGORIES = {  # share of the catalogue, list price range, cost/price ratio range
    "electronics": (0.30, (30, 900), (0.70, 0.85)),
    "home": (0.35, (8, 250), (0.45, 0.65)),
    "apparel": (0.35, (10, 150), (0.35, 0.55)),
}
CENT = Decimal("0.01")


def money(x) -> Decimal:
    return Decimal(str(x)).quantize(CENT, rounding=ROUND_HALF_UP)


def pick(rng: random.Random, weights: dict) -> str:
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def new_id(rng: random.Random) -> str:
    return str(uuid.UUID(int=rng.getrandbits(128), version=4))


def ts(d: datetime) -> str:
    return d.strftime("%Y-%m-%d %H:%M:%S")


def main() -> None:
    rng = random.Random(SEED)
    Faker.seed(SEED)
    fake = Faker("fr_FR")
    out = Path(os.environ.get("CSLAB_RAW_DIR", "/data/raw"))
    out.mkdir(parents=True, exist_ok=True)

    # ---- customers -------------------------------------------------------------------------
    customers = []
    for i in range(N_CUSTOMERS):
        customers.append({
            "customer_id": new_id(rng),
            "customer_email": f"{fake.user_name()}.{i}@{fake.free_email_domain()}",
            "country": pick(rng, COUNTRIES),
            "acquisition_channel": pick(rng, CHANNELS),
            "sla_code": pick(rng, SLA_CODES),
            "created_at": ts(datetime(2022, 1, 1) + timedelta(seconds=rng.randrange(int((START - datetime(2022, 1, 1)).total_seconds())))),
        })
    # a few loyal customers, many occasional ones (Pareto weights)
    cust_cum = list(accumulate(rng.paretovariate(1.5) for _ in customers))

    # ---- products --------------------------------------------------------------------------
    products = []
    for _ in range(N_PRODUCTS):
        category = rng.choices(list(CATEGORIES), weights=[c[0] for c in CATEGORIES.values()])[0]
        _, (lo, hi), (rlo, rhi) = CATEGORIES[category]
        price = money(rng.uniform(lo, hi))
        products.append({
            "product_id": new_id(rng),
            "product_name": f"{fake.word().capitalize()} {category}",
            "category": category,
            "list_price": price,
            "unit_cost": money(price * Decimal(str(rng.uniform(rlo, rhi)))),
        })
    prod_cum = list(accumulate(1 / (rank + 1) ** 0.8 for rank in range(N_PRODUCTS)))  # Zipf-like popularity

    # ---- orders: exact group sizes -----------------------------------------------------------
    idx = list(range(N_ORDERS))
    rng.shuffle(idx)
    cancelled = set(idx[:N_CANCELLED])
    multi = set(idx[N_CANCELLED:N_CANCELLED + N_MULTI])
    paid = [i for i in range(N_ORDERS) if i not in cancelled]
    rng.shuffle(paid)
    refunded = set(paid[:N_REFUNDED])
    partial = set(paid[N_REFUNDED:N_REFUNDED + N_PARTIAL])
    late = set(rng.sample(paid, N_LATE))
    internal = set(rng.sample(range(N_ORDERS), N_INTERNAL))

    # line counts: 1 (2 for multi), then the remaining lines spread at random, max 8 per order
    n_lines = [2 if i in multi else 1 for i in range(N_ORDERS)]
    extra = N_ITEMS - sum(n_lines)
    while extra:
        i = rng.randrange(N_ORDERS)
        if n_lines[i] < 8:
            n_lines[i] += 1
            extra -= 1

    # order dates: 365 days, more orders in late November (seasonality), uniform time of day
    days = [START + timedelta(days=d) for d in range((AS_OF - START).days + 1)]
    day_cum = list(accumulate(1.6 if (d.month == 11 and d.day >= 20) else 1.0 for d in days))

    orders, items, payments = [], [], []
    for i in range(N_ORDERS):
        cust = rng.choices(customers, cum_weights=cust_cum)[0]
        order_ts = rng.choices(days, cum_weights=day_cum)[0] + timedelta(seconds=rng.randrange(86_400))
        order_id = new_id(rng)
        gross = Decimal("0")
        for _ in range(n_lines[i]):
            prod = rng.choices(products, cum_weights=prod_cum)[0]
            promo = order_ts.month == 11 and order_ts.day >= 20
            qty = rng.choices([1, 2, 3], weights=PROMO_QTY_WEIGHTS if promo else QTY_WEIGHTS[cust["country"]])[0]
            if cust["acquisition_channel"] == "referral" and rng.random() < 0.25:
                qty += 1
            elif cust["acquisition_channel"] == "paid_search" and rng.random() < 0.25:
                qty = 1
            discount = rng.choice(["0", "0", "0", "0.10", "0.20"])
            unit_price = money(prod["list_price"] * (1 - Decimal(discount)))
            gross += unit_price * qty
            items.append({
                "order_item_id": new_id(rng), "order_id": order_id, "product_id": prod["product_id"],
                "quantity": qty, "unit_price": unit_price, "unit_cost": prod["unit_cost"],
            })
        shipping = Decimal("0.00") if gross >= 100 else Decimal(SHIPPING[cust["country"]])
        total = gross + shipping
        status = ("cancelled" if i in cancelled else "refunded" if i in refunded
                  else "partial_refund" if i in partial else "completed")
        orders.append({
            "order_id": order_id, "customer_id": cust["customer_id"], "order_timestamp": ts(order_ts),
            "status": status, "is_internal_test": str(i in internal).lower(), "shipping_amount": shipping,
        })
        if i in cancelled:
            continue
        delay = timedelta(hours=rng.uniform(49, 240)) if i in late else timedelta(minutes=rng.uniform(1, 360))
        first_ts = order_ts + delay
        if i in multi:  # e.g. a voucher, then a card for the rest
            first = money(total * Decimal(str(rng.uniform(0.10, 0.50))))
            splits = [("voucher", first, first_ts),
                      (pick(rng, {"card": 0.6, "paypal": 0.25, "bnpl": 0.15}), total - first,
                       first_ts + timedelta(minutes=rng.uniform(0, 30)))]
        else:
            splits = [(pick(rng, {"card": 0.6, "paypal": 0.25, "bnpl": 0.15}), total, first_ts)]
        refunds = [Decimal("0.00")] * len(splits)
        if status == "refunded":
            refunds = [amount for _, amount, _ in splits]
        elif status == "partial_refund":
            wanted = money(gross * Decimal(str(rng.uniform(0.01, 0.15))))
            refunds[-1] = min(wanted, splits[-1][1])
        for (method, amount, pay_ts), refund in zip(splits, refunds):
            payments.append({
                "payment_id": new_id(rng), "order_id": order_id, "payment_method": method,
                "paid_amount": amount, "refunded_amount": refund, "payment_timestamp": ts(pay_ts),
            })

    assert (len(customers), len(orders), len(items), len(payments)) == (N_CUSTOMERS, N_ORDERS, N_ITEMS, N_PAYMENTS)

    manifest = {"seed": SEED, "as_of": ts(AS_OF), "faker": faker.VERSION, "files": {}}
    for name, rows in [("customers", customers), ("products", products), ("orders", orders),
                       ("order_items", items), ("payments", payments)]:
        path = out / f"{name}.csv"
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        manifest["files"][name] = {"rows": len(rows), "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: v["rows"] for k, v in manifest["files"].items()}))


if __name__ == "__main__":
    main()
