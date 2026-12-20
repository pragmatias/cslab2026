"""Demo 4.1 - The protocol of the bench, checked before any session: the naive join, measured (C64).

The 15 questions of bench/questions.py (10 governed, two of them simple, and 5 exploratory) each have a
ground truth (bench/score.py on tests/truth.py). The raw SQL written with the grains in mind equals that
truth where the protocol expects raw SQL to succeed (Q01, Q02, Q11-Q15); the naive join of orders, lines
and payments does not (Q09: the trap exists). Output: output/demo_4_1_protocol.json. The transcripts are
scored by tests/test_demo_4_4_bench.py, the silver arm checked there too.
"""
import json
import sys
from decimal import Decimal

import clients

sys.path.insert(0, "/lab/bench")
import questions  # noqa: E402
import score  # noqa: E402


# region: reference_sql
REFERENCE_SQL = {
    "Q01": "select sum(shipping_amount) from gold.fct_orders where not is_cancelled and not is_internal_test",
    "Q02": """select acquisition_channel, count(*) from gold.fct_orders
              where not is_cancelled and not is_internal_test group by 1""",
    "Q11": """select count(*) from gold.fct_orders where not is_cancelled and not is_internal_test
              and first_payment_ts - order_ts > interval '48 hours'""",
    "Q12": """select extract(isodow from order_ts)::int, count(*) from gold.fct_orders
              where not is_cancelled and not is_internal_test group by 1 order by 2 desc limit 1""",
    "Q13": """select country, 100.0 * avg(is_cancelled::int) from gold.fct_orders
              where not is_internal_test group by 1""",
    "Q14": """select p.product_name, sum(i.quantity) from gold.fct_order_items i
              join gold.dim_products p using (product_id)
              where not i.is_cancelled and not i.is_internal_test group by 1 order by 2 desc limit 3""",
    "Q15": """select count(*) from gold.fct_payments where not is_cancelled and not is_internal_test
              and refunded_amount > 0 and refunded_amount < paid_amount""",
}
# The join an agent writes without knowing the grains: payments and lines both hang off the order.
NAIVE_Q09 = """select sum(p.paid_amount - p.refunded_amount)
               from gold.fct_orders o join gold.fct_order_items i using (order_id)
               join gold.fct_payments p using (order_id)
               where o.acquisition_channel = 'paid_search' and not o.is_internal_test"""
# endregion: reference_sql

WEEKDAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]


def run_reference(qid, rows):
    if qid == "Q01":
        return float(rows[0][0])
    if qid in ("Q11", "Q15"):
        return int(rows[0][0])
    if qid == "Q02":
        return {k: int(v) for k, v in rows}
    if qid == "Q12":
        return WEEKDAYS[rows[0][0] - 1]
    if qid == "Q13":
        return {k: float(v) for k, v in rows}
    if qid == "Q14":
        return [name for name, _ in rows]


def test_protocol_is_sound(output_dir):
    qs = questions.QUESTIONS
    assert [q["id"] for q in qs] == [f"Q{i:02d}" for i in range(1, 16)]
    assert [q["scope"] for q in qs] == ["governed"] * 10 + ["exploratory"] * 5
    assert sum(q["simple"] for q in qs) >= 2
    want = score.expected()
    assert set(want) == {q["id"] for q in qs}
    record = {"reference_sql": {}}
    conn = clients.gold("role_global")
    for qid, sql in REFERENCE_SQL.items():
        answer = run_reference(qid, clients.query(conn, sql))
        record["reference_sql"][qid] = {"exact": score.equal(answer, want[qid])}
    naive = Decimal(clients.query(conn, NAIVE_Q09)[0][0])
    record["naive_join_Q09"] = {"net_revenue": float(naive), "truth": float(want["Q09"]["net_revenue"]),
                                "exact": score.equal(float(naive), want["Q09"]["net_revenue"])}
    (output_dir / "demo_4_1_protocol.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    assert all(v["exact"] for v in record["reference_sql"].values()), record
    assert not record["naive_join_Q09"]["exact"], record      # the trap is a real one
