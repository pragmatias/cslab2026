"""Demo 2.2 - Fan-out at three grains: orders (shipping), order lines (items) and payments (collected).

The naive question is items_gross_revenue, shipping_revenue and collected_amount by
category x payment_method. The naive SQL joins fct_orders, fct_order_items and fct_payments,
filters each amount exactly as the governed measure does (FILTER clauses), and sums. Cube answers
the same question on the commerce_metrics view. Both are compared, cell by cell, with
tests/truth.py (three_grains_by_category_method). Recorded in output/demo_2_2_fan_out.json.
"""
import json
from decimal import Decimal

import clients
import truth

M = ["items_gross_revenue", "shipping_revenue", "collected_amount"]

# region: naive_sql
NAIVE_SQL = """
SELECT i.category, p.payment_method,
       sum(i.line_gross_amount) FILTER (WHERE NOT o.is_cancelled AND NOT o.is_internal_test),
       sum(o.shipping_amount)   FILTER (WHERE NOT o.is_cancelled AND NOT o.is_internal_test),
       sum(p.paid_amount)       FILTER (WHERE NOT o.is_internal_test)
FROM gold.fct_orders o
JOIN gold.fct_order_items i ON i.order_id = o.order_id
JOIN gold.fct_payments p ON p.order_id = o.order_id
GROUP BY 1, 2
"""
# endregion: naive_sql


# region: naive_total_sql
NAIVE_TOTAL_SQL = """
SELECT sum(i.line_gross_amount) FILTER (WHERE NOT o.is_cancelled AND NOT o.is_internal_test),
       sum(o.shipping_amount)   FILTER (WHERE NOT o.is_cancelled AND NOT o.is_internal_test),
       sum(p.paid_amount)       FILTER (WHERE NOT o.is_internal_test)
FROM gold.fct_orders o
JOIN gold.fct_order_items i ON i.order_id = o.order_id
JOIN gold.fct_payments p ON p.order_id = o.order_id
"""
# endregion: naive_total_sql


def totals() -> dict[str, dict[str, Decimal]]:
    """The three amounts with no dimension: truth, naive SQL, Cube."""
    with clients.gold() as conn:
        naive = dict(zip(M, (Decimal(v) for v in clients.query(conn, NAIVE_TOTAL_SQL)[0])))
    row = clients.cube_load({"measures": [f"commerce_metrics.{m}" for m in M]})[0]
    cube = {m: Decimal(str(row[f"commerce_metrics.{m}"])) for m in M}
    expected = {"items_gross_revenue": truth.items_gross_revenue(), "shipping_revenue": truth.shipping_revenue(),
                "collected_amount": truth.collected_amount()}
    return {"truth": expected, "naive_sql": naive, "cube": cube}


def naive_cells() -> dict[tuple[str, str], dict[str, Decimal]]:
    with clients.gold() as conn:
        rows = clients.query(conn, NAIVE_SQL)
    return {(c, m): dict(zip(M, (Decimal(v or 0) for v in vals))) for c, m, *vals in rows}


def cube_cells() -> dict[tuple[str, str], dict[str, Decimal]]:
    q = {"measures": [f"commerce_metrics.{m}" for m in M], "dimensions": ["commerce_metrics.category", "commerce_metrics.payment_method"]}
    rows = clients.cube_load(q)
    return {(r["commerce_metrics.category"], r["commerce_metrics.payment_method"]):
            {m: Decimal(str(r[f"commerce_metrics.{m}"] or 0)) for m in M} for r in rows}


def wrong_cells(cells, expected) -> dict[str, int]:
    keys = set(cells) | set(expected)
    return {m: sum(1 for k in keys if clients.cents(cells.get(k, {}).get(m, 0)) != clients.cents(expected.get(k, {}).get(m, 0)))
            for m in M}


def test_naive_sql_is_wrong_and_cube_returns_the_truth_per_grain(output_dir):
    expected, naive, cube = truth.three_grains_by_category_method(), naive_cells(), cube_cells()
    total = lambda cells, m: sum((c[m] for c in cells.values()), Decimal("0"))
    grand = totals()
    wrong_naive, wrong_cube = wrong_cells(naive, expected), wrong_cells(cube, expected)
    result = {
        "cells": len(expected),
        "wrong_cells": {"naive_sql": wrong_naive, "cube": wrong_cube},
        "sum_of_cells": {m: {"truth": str(clients.cents(total(expected, m))),
                                   "naive_sql": str(clients.cents(total(naive, m))),
                                   "cube": str(clients.cents(total(cube, m)))} for m in M},
        "naive_sql_gap_pct": {m: str(((total(naive, m) - total(expected, m)) / total(expected, m) * 100).quantize(Decimal("0.01"))) for m in M},
        "total_without_dimension": {
            source: {m: str(clients.cents(v)) for m, v in amounts.items()} for source, amounts in grand.items()},
        "naive_sql_total_gap_pct": {m: str(((grand["naive_sql"][m] - grand["truth"][m]) / grand["truth"][m] * 100).quantize(Decimal("0.01"))) for m in M},
    }
    (output_dir / "demo_2_2_fan_out.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    assert any(wrong_naive.values()), "the naive SQL is right on every cell: no fan-out on this dataset"
    assert all(clients.cents(grand["cube"][m]) == clients.cents(grand["truth"][m]) for m in M), grand
    assert not any(wrong_cube.values()), f"Cube away from the truth: {wrong_cube}"
