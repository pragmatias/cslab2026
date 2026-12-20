"""reference value of the cslab lab, computed in pure Python (Decimal) from the generated CSV files.

Independent of PostgreSQL, dbt and Cube: no SQL, no import of the lab's clients. Each measure is
computed at its own grain (orders, order lines, payments), then combined.

Rules:
  net_revenue      = sum(paid - refunded) over payments, internal test orders excluded
  net_order_count  = orders neither cancelled nor internal tests
  aov_net          = net_revenue / net_order_count            (ratio of sums)
  gross revenue    = sum(quantity x unit_price) over lines, cancelled and internal test orders excluded
  gross_margin_pct = sum(revenue - cost) / sum(revenue) over the same lines
Filters: country, acquisition_channel, period (order date) apply to the order. A category filter
applies to the line; an order-grain measure then keeps the orders with at least one line of that
category (that is what a join from orders to order lines does).
"""
import csv
import json
import os
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

RAW_DIR = Path(os.environ.get("CSLAB_RAW_DIR", "/data/raw"))


@dataclass(frozen=True)
class Filter:
    country: str | None = None
    acquisition_channel: str | None = None
    category: str | None = None
    period: tuple[date, date] | None = None  # inclusive bounds, on the order date


def _read(name: str) -> list[dict]:
    with (RAW_DIR / f"{name}.csv").open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


@lru_cache(maxsize=1)
def data():
    customers = {c["customer_id"]: c for c in _read("customers")}
    category = {p["product_id"]: p["category"] for p in _read("products")}
    orders = {}
    for o in _read("orders"):
        c = customers[o["customer_id"]]
        orders[o["order_id"]] = {
            "country": c["country"], "channel": c["acquisition_channel"],
            "date": date.fromisoformat(o["order_timestamp"][:10]),
            "ts": datetime.fromisoformat(o["order_timestamp"]), "customer": o["customer_id"],
            "cancelled": o["status"] == "cancelled", "internal": o["is_internal_test"] == "true",
            "categories": set(),
        }
    lines = []
    for i in _read("order_items"):
        cat = category[i["product_id"]]
        orders[i["order_id"]]["categories"].add(cat)
        qty = Decimal(i["quantity"])
        lines.append((i["order_id"], cat, qty * Decimal(i["unit_price"]), qty * Decimal(i["unit_cost"])))
    payments = [(p["order_id"], Decimal(p["paid_amount"]) - Decimal(p["refunded_amount"])) for p in _read("payments")]
    return orders, lines, payments


def _order_ok(o: dict, f: Filter) -> bool:
    return ((f.country is None or o["country"] == f.country)
            and (f.acquisition_channel is None or o["channel"] == f.acquisition_channel)
            and (f.period is None or f.period[0] <= o["date"] <= f.period[1])
            and (f.category is None or f.category in o["categories"]))


def net_revenue(f: Filter = Filter()) -> Decimal:
    orders, _, payments = data()
    return sum((amount for oid, amount in payments
                if not orders[oid]["internal"] and _order_ok(orders[oid], f)), Decimal("0"))


def net_order_count(f: Filter = Filter()) -> int:
    orders, _, _ = data()
    return sum(1 for o in orders.values() if not o["cancelled"] and not o["internal"] and _order_ok(o, f))


def aov_net(f: Filter = Filter()) -> Decimal:
    return net_revenue(f) / net_order_count(f)


def _lines(f: Filter):
    orders, lines, _ = data()
    order_f = Filter(f.country, f.acquisition_channel, None, f.period)
    for oid, cat, gross, cost in lines:
        o = orders[oid]
        if not o["cancelled"] and not o["internal"] and _order_ok(o, order_f) and (f.category is None or cat == f.category):
            yield oid, cat, gross, cost


def items_gross_revenue(f: Filter = Filter()) -> Decimal:
    return sum((g for _, _, g, _ in _lines(f)), Decimal("0"))


def gross_margin_pct(f: Filter = Filter()) -> Decimal:
    gross = cost = Decimal("0")
    for _, _, g, c in _lines(f):
        gross += g
        cost += c
    return (gross - cost) / gross


def net_revenue_by_country(f: Filter = Filter()) -> dict[str, Decimal]:
    orders, _, payments = data()
    out: dict[str, Decimal] = {}
    for oid, amount in payments:
        o = orders[oid]
        if not o["internal"] and _order_ok(o, f):
            out[o["country"]] = out.get(o["country"], Decimal("0")) + amount
    return out


def categories() -> list[str]:
    _, lines, _ = data()
    return sorted({cat for _, cat, _, _ in lines})


def shipping_revenue() -> Decimal:
    orders, _, _ = data()
    return sum((Decimal(o["shipping_amount"]) for o in _read("orders")
                if not orders[o["order_id"]]["cancelled"] and not orders[o["order_id"]]["internal"]), Decimal("0"))


def collected_amount() -> Decimal:
    orders, _, _ = data()
    return sum((Decimal(p["paid_amount"]) for p in _read("payments") if not orders[p["order_id"]]["internal"]), Decimal("0"))


# region: three_grains
def three_grains_by_category_method() -> dict[tuple[str, str], dict[str, Decimal]]:
    """items_gross_revenue, shipping_revenue and collected_amount by (category, payment_method).

    One cell (c, m) holds the orders with at least one line of category c AND at least one payment
    of method m. Inside a cell each measure is summed once, at its own grain: lines of category c,
    the shipping of the order, the payments of method m. An order with two categories or two
    methods therefore sits in several cells, and the cells add up to more than the total.
    Exclusions are those of the measures: lines and shipping skip cancelled and internal test
    orders; collected_amount skips internal test orders only.
    """
    orders, lines, _ = data()
    shipping = {o["order_id"]: Decimal(o["shipping_amount"]) for o in _read("orders")}
    payments = [(p["order_id"], p["payment_method"], Decimal(p["paid_amount"])) for p in _read("payments")]
    methods: dict[str, set[str]] = {}
    for oid, method, _ in payments:
        methods.setdefault(oid, set()).add(method)
    cells: dict[tuple[str, str], dict[str, Decimal]] = {}

    def cell(c: str, m: str) -> dict[str, Decimal]:
        return cells.setdefault((c, m), {"items_gross_revenue": Decimal("0"), "shipping_revenue": Decimal("0"),
                                         "collected_amount": Decimal("0")})

    for oid, c, gross, _cost in lines:
        o = orders[oid]
        if not o["cancelled"] and not o["internal"]:
            for m in methods.get(oid, ()):
                cell(c, m)["items_gross_revenue"] += gross
    for oid, o in orders.items():
        if not o["cancelled"] and not o["internal"]:
            for c in o["categories"]:
                for m in methods.get(oid, ()):
                    cell(c, m)["shipping_revenue"] += shipping[oid]
    for oid, method, paid in payments:
        o = orders[oid]
        if not o["internal"]:
            for c in o["categories"]:
                cell(c, method)["collected_amount"] += paid
    return cells
# endregion: three_grains


# region: active_customers
def as_of() -> datetime:
    """Reference date of the 30/90-day windows, fixed by the generator (never now())."""
    return datetime.fromisoformat(json.loads((RAW_DIR / "MANIFEST.json").read_text())["as_of"])


def active_customers(version: str) -> int:
    """Customers counted as active, by version of the rule.

    v1: at least 1 non-cancelled order in the 30 days up to as_of.
    v2: at least 2 distinct non-cancelled orders in the 90 days up to as_of, net (paid - refunded)
        over those orders > 0, internal test orders excluded.
    Window: order_ts > as_of - N days and order_ts <= as_of.
    """
    orders, _, payments = data()
    net: dict[str, Decimal] = {}
    for oid, amount in payments:
        net[oid] = net.get(oid, Decimal("0")) + amount
    days, min_orders, internal_out = (30, 1, False) if version == "v1" else (90, 2, True)
    end = as_of()
    start = end - timedelta(days=days)
    per_customer: dict[str, list[Decimal]] = {}
    for oid, o in orders.items():
        if o["cancelled"] or (internal_out and o["internal"]) or not (start < o["ts"] <= end):
            continue
        per_customer.setdefault(o["customer"], []).append(net.get(oid, Decimal("0")))
    return sum(1 for amounts in per_customer.values()
               if len(amounts) >= min_orders and (version == "v1" or sum(amounts) > 0))
# endregion: active_customers


# region: refund_cap_breaches
CAPS = {"SLA-4H": Decimal("0.10"), "SLA-24H": Decimal("0.05"), "SLA-72H": Decimal("0.02")}


def refund_cap_breaches() -> dict:
    """Partial refunds above the cap of the customer's SLA contract (data/unstructured_docs/contrat_*.md).

    Clause (article 2): a partial refund may not exceed cap x gross items revenue of the order
    (sum of quantity x unit_price over its lines, shipping excluded). Orders with status
    partial_refund only; internal test orders excluded. Caps are those written in the contracts.
    """
    orders, lines, payments = data()
    sla = {c["customer_id"]: c["sla_code"] for c in _read("customers")}
    gross: dict[str, Decimal] = {}
    for oid, _cat, g, _cost in lines:
        gross[oid] = gross.get(oid, Decimal("0")) + g
    refunded: dict[str, Decimal] = {}
    for p in _read("payments"):
        refunded[p["order_id"]] = refunded.get(p["order_id"], Decimal("0")) + Decimal(p["refunded_amount"])
    status = {o["order_id"]: o["status"] for o in _read("orders")}
    checked, breaches = 0, []
    for oid, o in orders.items():
        if status[oid] != "partial_refund" or o["internal"]:
            continue
        checked += 1
        code = sla[o["customer"]]
        if refunded.get(oid, Decimal("0")) > CAPS[code] * gross[oid]:
            breaches.append(oid)
    by_sla: dict[str, int] = {}
    for oid in breaches:
        code = sla[orders[oid]["customer"]]
        by_sla[code] = by_sla.get(code, 0) + 1
    return {"checked": checked, "breaches": sorted(breaches), "by_sla": dict(sorted(by_sla.items()))}
# endregion: refund_cap_breaches


# ---- Benchmark of part 04 (bench/questions.py): truth of the 15 questions, same rules, still no SQL.
def net_order_count_by_channel() -> dict[str, int]:
    orders, _, _ = data()
    return {ch: net_order_count(Filter(acquisition_channel=ch)) for ch in sorted({o["channel"] for o in orders.values()})}


def gross_margin_pct_by_category() -> dict[str, Decimal]:
    return {cat: gross_margin_pct(Filter(category=cat)) for cat in categories()}


def net_revenue_share_of_country(country: str) -> Decimal:
    return net_revenue(Filter(country=country)) / net_revenue()


def first_payment_delay_over(hours: int) -> int:
    """Orders (not cancelled, not internal) whose first payment comes more than `hours` after the order."""
    orders, _, _ = data()
    first: dict[str, datetime] = {}
    for p in _read("payments"):
        ts = datetime.fromisoformat(p["payment_timestamp"])
        if p["order_id"] not in first or ts < first[p["order_id"]]:
            first[p["order_id"]] = ts
    return sum(1 for oid, ts in first.items()
               if not orders[oid]["cancelled"] and not orders[oid]["internal"]
               and ts - orders[oid]["ts"] > timedelta(hours=hours))


WEEKDAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def orders_by_weekday() -> dict[str, int]:
    orders, _, _ = data()
    out = dict.fromkeys(WEEKDAYS, 0)
    for o in orders.values():
        if not o["cancelled"] and not o["internal"]:
            out[WEEKDAYS[o["ts"].weekday()]] += 1
    return out


def cancellation_rate_by_country() -> dict[str, Decimal]:
    """Percent of orders cancelled, internal test orders excluded from numerator and denominator."""
    orders, _, _ = data()
    total: dict[str, int] = {}
    cancelled: dict[str, int] = {}
    for o in orders.values():
        if o["internal"]:
            continue
        total[o["country"]] = total.get(o["country"], 0) + 1
        cancelled[o["country"]] = cancelled.get(o["country"], 0) + (1 if o["cancelled"] else 0)
    return {c: Decimal(100 * cancelled[c]) / Decimal(total[c]) for c in sorted(total)}


def units_by_product() -> dict[str, int]:
    """Units sold per product name, cancelled and internal test orders excluded."""
    orders, _, _ = data()
    names = {p["product_id"]: p["product_name"] for p in _read("products")}
    out: dict[str, int] = {}
    for i in _read("order_items"):
        o = orders[i["order_id"]]
        if not o["cancelled"] and not o["internal"]:
            out[names[i["product_id"]]] = out.get(names[i["product_id"]], 0) + int(i["quantity"])
    return out


def partial_refund_payments() -> int:
    """Payments with 0 < refunded < paid, cancelled and internal test orders excluded."""
    orders, _, _ = data()
    return sum(1 for p in _read("payments")
               if not orders[p["order_id"]]["cancelled"] and not orders[p["order_id"]]["internal"]
               and Decimal("0") < Decimal(p["refunded_amount"]) < Decimal(p["paid_amount"]))
