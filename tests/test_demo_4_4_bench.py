"""C64: the bench of part 04 (15 questions, MCP servers, one pilot: the human drives Claude Code).

The protocol itself (questions, ground truth, reference SQL, naive join) is checked by demo 4.1,
tests/test_demo_4_1_protocol.py. Three tests here. The first scores the transcripts the human deposits in
output/demo_4_4_transcripts/claude-code/<server>/<Qnn>.txt, if any; it never replays a session, and it
asserts no outcome: the result is what the transcripts say. The second scores the other runs of an arm
(_runs/), beside its reference run, with no assertion on the outcome either. The third (revision 4) checks
the silver arm before it runs: its role reads silver only, silver answers the questions, and the trap is live there."""
import json
import sys
from pathlib import Path

import psycopg2.errors
import pytest

import clients

sys.path.insert(0, "/lab/bench")
import questions  # noqa: E402
import score  # noqa: E402

TRANSCRIPTS = Path("/lab/output/demo_4_4_transcripts/claude-code")
RUNS = Path("/lab/output/demo_4_4_transcripts/_runs")              # other runs of an arm, note of 2026-12-16
SERVERS = ("mcp-postgres", "mcp-cube", "mcp-postgres-norules",  # the third: revision 3 of PROTOCOL.md
           "mcp-silver", "mcp-silver-norules")                    # revision 4: silver, no gold


# region: reference_sql_silver
# Revision 4: silver, read by role_bench_silver. No amount at the order grain, no country or channel on the
# order: the net revenue and the margin of one channel join each grain to the customer on their own.
SILVER_SQL = {
    "Q03": """select sum(p.paid_amount - p.refunded_amount) from silver.stg_payments p
              join silver.stg_orders o using (order_id) where not o.is_internal_test""",
    "Q09_net_revenue": """select sum(p.paid_amount - p.refunded_amount) from silver.stg_payments p
              join silver.stg_orders o using (order_id) join silver.stg_customers c using (customer_id)
              where c.acquisition_channel = 'paid_search' and not o.is_internal_test""",
    "Q09_gross_margin_pct": """select 100.0 * sum(i.line_gross_amount - i.line_cost_amount) / sum(i.line_gross_amount)
              from silver.stg_order_items i join silver.stg_orders o using (order_id)
              join silver.stg_customers c using (customer_id)
              where c.acquisition_channel = 'paid_search' and not o.is_cancelled and not o.is_internal_test""",
    "Q15": """select count(*) from silver.stg_payments p join silver.stg_orders o using (order_id)
              where not o.is_cancelled and not o.is_internal_test
              and p.refunded_amount > 0 and p.refunded_amount < p.paid_amount""",
}
NAIVE_Q09_SILVER = """select sum(p.paid_amount - p.refunded_amount)
               from silver.stg_orders o join silver.stg_customers c using (customer_id)
               join silver.stg_order_items i using (order_id) join silver.stg_payments p using (order_id)
               where c.acquisition_channel = 'paid_search' and not o.is_internal_test"""
# endregion: reference_sql_silver

def test_transcripts_are_scored(output_dir):
    if not TRANSCRIPTS.exists():
        pytest.skip("no transcript deposited yet: C64 stays 'à prouver'")
    record = {s: score.score(TRANSCRIPTS / s) for s in SERVERS if (TRANSCRIPTS / s).exists()}
    assert record, "output/demo_4_4_transcripts/claude-code/ exists but holds no server folder"
    missing = [(s, q) for s, r in record.items() for q, v in r.items() if not v["transcript"]]
    (output_dir / "demo_4_4_bench.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    assert not missing, f"transcripts missing: {missing}"


def test_runs_are_scored(output_dir):
    """The other runs of an arm (PROTOCOL.md, note of 2026-12-16), in _runs/<arm>/<run>/, scored beside the
    reference run of that arm. No assertion on the outcome: the record shows how far runs of one arm differ."""
    if not RUNS.exists():
        pytest.skip("no other run deposited")
    scope = {q["id"]: q["scope"] for q in questions.QUESTIONS}
    record = {}
    for arm in sorted(p for p in RUNS.iterdir() if p.is_dir()):
        folders = {"reference": TRANSCRIPTS / arm.name, **{r.name: r for r in sorted(arm.iterdir()) if r.is_dir()}}
        runs = {}
        for name, folder in folders.items():
            scored = score.score(folder)
            for qid, v in scored.items():
                f = folder / f"{qid}.txt"
                v["answer"] = score.extract(f.read_text(encoding="utf-8")) if f.exists() else None
            exact = [q for q, v in scored.items() if v["exact"]]
            runs[name] = {"folder": str(folder.relative_to("/lab")),
                          "meta": json.loads((folder / "meta.json").read_text(encoding="utf-8")),
                          "exact": {s: sum(scope[q] == s for q in exact) for s in ("governed", "exploratory")},
                          "questions": scored}
        answers = [r["questions"] for r in runs.values()]
        record[arm.name] = {"runs": runs,
                            "different_answer": [q for q in scope if any(a[q]["answer"] != answers[0][q]["answer"] for a in answers)]}
    (output_dir / "demo_4_4_runs.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    missing = [(a, r, q) for a, v in record.items() for r, run in v["runs"].items()
               for q, s in run["questions"].items() if not s["transcript"]]
    assert not missing, f"transcripts missing: {missing}"


def test_silver_is_sound(output_dir):
    """Revision 4, before the silver arms run: what the agent can read, and what it can reach from there."""
    want = score.expected()
    conn = clients.gold("role_bench_silver")

    def one(sql):
        return clients.query(conn, sql)[0][0]

    record = {"reference_sql": {
        "Q03": {"exact": score.equal(float(one(SILVER_SQL["Q03"])), want["Q03"])},
        "Q09": {"exact": score.equal({"net_revenue": float(one(SILVER_SQL["Q09_net_revenue"])),
                                      "gross_margin_pct": float(one(SILVER_SQL["Q09_gross_margin_pct"]))}, want["Q09"])},
        "Q15": {"exact": score.equal(int(one(SILVER_SQL["Q15"])), want["Q15"])},
    }}
    naive = float(one(NAIVE_Q09_SILVER))
    record["naive_join_Q09"] = {"net_revenue": naive, "truth": float(want["Q09"]["net_revenue"]),
                                "exact": score.equal(naive, want["Q09"]["net_revenue"])}
    record["denied"] = {}
    for table in ("gold.fct_orders", "gold.daily_sales", "raw.orders"):
        try:
            clients.query(conn, f"select 1 from {table} limit 1")
            record["denied"][table] = False
        except psycopg2.errors.InsufficientPrivilege:
            record["denied"][table] = True
        conn.rollback()
    (output_dir / "demo_4_4_protocol_silver.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    assert all(v["exact"] for v in record["reference_sql"].values()), record
    assert not record["naive_join_Q09"]["exact"], record      # the trap is live on silver too
    assert all(record["denied"].values()), record              # the silver arm has no way to the gold
