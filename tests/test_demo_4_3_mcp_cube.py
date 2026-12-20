"""Demo 4.3 - an agent reaches the governed metrics through Cube's REST API (MCP Cube) without writing or
rewriting any SQL. The server exposes two tools and no SQL tool; the ten governed questions of the
bench (bench/questions.py) are answered by queries made only of member references; each answer equals
the reference value; and the members the five exploratory questions need are not in the view."""
import json
from decimal import Decimal

import clients

import sys
sys.path.insert(0, "/lab/bench")
import score  # noqa: E402  (bench/score.py: expected() reads tests/truth.py)

CV = "commerce_metrics."
PAID_SEARCH = {"member": CV + "acquisition_channel", "operator": "equals", "values": ["paid_search"]}
FRANCE = {"member": CV + "country", "operator": "equals", "values": ["FR"]}


# region: governed_queries
GOVERNED = {
    "Q01": {"measures": [CV + "shipping_revenue"]},
    "Q02": {"measures": [CV + "net_order_count"], "dimensions": [CV + "acquisition_channel"]},
    "Q03": {"measures": [CV + "net_revenue"]},
    "Q04": {"measures": [CV + "aov_net"]},
    "Q05": {"measures": [CV + "net_revenue"], "dimensions": [CV + "country"]},
    "Q06": {"measures": [CV + "gross_margin_pct"]},
    "Q07": {"measures": [CV + "gross_margin_pct"], "dimensions": [CV + "category"]},
    "Q08": {"measures": [CV + "active_customers"]},
    "Q09": {"measures": [CV + "net_revenue", CV + "gross_margin_pct"], "filters": [PAID_SEARCH]},
    "Q10": {"measures": [CV + "net_revenue_share_all_countries"], "filters": [FRANCE]},
}
# endregion: governed_queries


def shape(qid: str, rows: list[dict]):
    """Rows of Cube -> the answer in the unit of the question (percent for rates and shares)."""
    num = lambda v: Decimal(str(v))
    key = lambda name: CV + name
    if qid in ("Q01", "Q03", "Q04", "Q08"):
        return num(next(iter(rows[0].values())))
    if qid == "Q02":
        return {r[key("acquisition_channel")]: int(r[key("net_order_count")]) for r in rows}
    if qid == "Q05":
        return {r[key("country")]: num(r[key("net_revenue")]) for r in rows}
    if qid == "Q06":
        return 100 * num(rows[0][key("gross_margin_pct")])
    if qid == "Q07":
        return {r[key("category")]: 100 * num(r[key("gross_margin_pct")]) for r in rows}
    if qid == "Q09":
        return {"net_revenue": num(rows[0][key("net_revenue")]), "gross_margin_pct": 100 * num(rows[0][key("gross_margin_pct")])}
    if qid == "Q10":
        return 100 * num(rows[0][key("net_revenue_share_all_countries")])
    raise KeyError(qid)


def as_json(v):
    if isinstance(v, dict):
        return {k: as_json(x) for k, x in v.items()}
    return float(v) if isinstance(v, Decimal) else v


def test_governed_questions_by_member_references(output_dir):
    mcp = clients.McpSession()
    names = mcp.tool_names()
    assert sorted(names) == ["cube_load", "cube_meta"], names      # no SQL tool by construction
    want = score.expected()
    record = {"tools": names, "questions": {}}
    for qid, q in GOVERNED.items():
        rows = mcp.call("cube_load", q)
        assert isinstance(rows, list), rows
        answer = as_json(shape(qid, rows))
        record["questions"][qid] = {"request": q, "answer": answer, "exact": score.equal(answer, want[qid])}
    (output_dir / "demo_4_3_mcp_cube.json").write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    compact = {k: {"answer": v["answer"], "exact": v["exact"]} for k, v in record["questions"].items()}
    (output_dir / "demo_4_3_answers.json").write_text(json.dumps(compact, indent=1, ensure_ascii=False), encoding="utf-8")
    wrong = {k: v for k, v in record["questions"].items() if not v["exact"]}
    assert not wrong, wrong


def test_exploratory_members_are_not_in_the_view(output_dir):
    meta = clients.McpSession().call("cube_meta", {})
    members = {m["name"].removeprefix(CV) for m in meta}
    assert {"order_ts", "country", "net_revenue", "category"} <= members
    # What Q11-Q15 need: first payment delay, weekday, cancelled orders, product name, refund per payment.
    for needed in ("first_payment_ts", "weekday", "product_name", "refunded_amount", "paid_amount", "is_cancelled"):
        assert needed not in members, needed
