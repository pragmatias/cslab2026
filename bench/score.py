"""Scores the answers of the bench against tests/truth.py. Never replays a session.

A transcript is a text file (output/demo_4_4_transcripts/claude-code/<server>/<Qnn>.txt, one per question) whose last
line starting with RÉPONSE: carries the answer as JSON. Exactness: numbers and values equal the truth
to 0.01 (counts exactly), words and lists exactly.
"""
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))
import truth  # noqa: E402

TOL = Decimal("0.01")


def pct(x):
    return Decimal(100) * x


def expected() -> dict:
    top3 = [n for n, _ in sorted(truth.units_by_product().items(), key=lambda kv: -kv[1])[:3]]
    weekdays = truth.orders_by_weekday()
    channel = truth.Filter(acquisition_channel="paid_search")
    return {
        "Q01": truth.shipping_revenue(),
        "Q02": truth.net_order_count_by_channel(),
        "Q03": truth.net_revenue(),
        "Q04": truth.aov_net(),
        "Q05": truth.net_revenue_by_country(),
        "Q06": pct(truth.gross_margin_pct()),
        "Q07": {k: pct(v) for k, v in truth.gross_margin_pct_by_category().items()},
        "Q08": truth.active_customers("v1"),
        "Q09": {"net_revenue": truth.net_revenue(channel), "gross_margin_pct": pct(truth.gross_margin_pct(channel))},
        "Q10": pct(truth.net_revenue_share_of_country("FR")),
        "Q11": truth.first_payment_delay_over(48),
        "Q12": max(weekdays, key=weekdays.get),
        "Q13": truth.cancellation_rate_by_country(),
        "Q14": top3,
        "Q15": truth.partial_refund_payments(),
    }


def extract(text: str):
    """The JSON after the last 'RÉPONSE:' marker, or None."""
    found = re.findall(r"^\s*RÉPONSE\s*:\s*(.+?)\s*$", text, flags=re.M)
    if not found:
        return None
    try:
        return json.loads(found[-1])
    except json.JSONDecodeError:
        return None


def equal(answer, want) -> bool:
    if isinstance(want, dict):
        return (isinstance(answer, dict) and set(answer) == set(want)
                and all(equal(answer[k], want[k]) for k in want))
    if isinstance(want, list):
        return answer == want
    if isinstance(want, str):
        return answer == want
    if isinstance(answer, bool) or not isinstance(answer, (int, float)):
        return False
    if isinstance(want, int):
        return Decimal(str(answer)) == want
    return abs(Decimal(str(answer)) - want) <= TOL


def score(directory: Path) -> dict:
    want = expected()
    result = {}
    for qid in want:
        f = directory / f"{qid}.txt"
        answer = extract(f.read_text(encoding="utf-8")) if f.exists() else None
        result[qid] = {"transcript": f.exists(), "answered": answer is not None, "exact": equal(answer, want[qid]) if answer is not None else False}
    return result


if __name__ == "__main__":
    print(json.dumps(score(Path(sys.argv[1])), indent=2, ensure_ascii=False))
