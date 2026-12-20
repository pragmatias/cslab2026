"""Demo 4.5 - an agent (Claude Code) reads the three SLA contracts through an MCP server.

Two tests. The first checks the protocol before any run: the server exposes exactly three read-only
tools, the text of the contracts carries what the five questions ask (cap, delay, clause of total
refund), and the reference value matches that text. The second scores the transcripts the human deposits
in output/demo_4_5_transcripts/<client>/mcp-contracts/<Knn>.txt, if any; it never replays a session and asserts no
outcome. Output: output/demo_4_5_protocol.json (and output/demo_4_5_bench.json when transcripts exist)."""
import json
import re
import sys
from pathlib import Path

import pytest

import clients

sys.path.insert(0, "/lab/bench")
import contracts  # noqa: E402

CLIENTS = ("claude-code",)


def test_protocol_is_sound(output_dir):
    session = clients.McpSession(url="http://localhost:8082/mcp")
    tools = sorted(session.tool_names())
    assert tools == ["list_contracts", "read_contract", "search_contracts"]
    listing = session.call("list_contracts", {})
    text = {c: session.call("read_contract", {"name": c}) for c in ("SLA-4H", "SLA-24H", "SLA-72H")}
    found = {}
    for code, body in text.items():
        cap = re.search(r"ne peut pas dépasser\s+(\d+)\s*%", body)
        delay = re.search(r"délai de traitement des demandes de (\d+) heures", body)
        total_free = "n'est pas soumis au plafond" in body
        found[code] = {"cap_pct": int(cap.group(1)), "delay_h": int(delay.group(1)), "total_refund_free": total_free}
    want = contracts.expected()
    assert found["SLA-72H"]["cap_pct"] == want["K01"]
    assert max(found, key=lambda c: found[c]["cap_pct"]) == want["K02"]
    assert found["SLA-4H"]["delay_h"] == want["K03"]
    assert all(v["total_refund_free"] for v in found.values()) and want["K04"] == "non"
    assert sorted(found, key=lambda c: found[c]["cap_pct"]) == want["K05"]
    hits = session.call("search_contracts", {"query": "plafond"})
    record = {"tools": tools, "contracts_listed": listing, "read_from_text": found,
              "expected": {k: (float(v) if not isinstance(v, (str, list, int)) else v) for k, v in want.items()},
              "cap_search_hits": len(hits)}
    (output_dir / "demo_4_5_protocol.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def test_transcripts_are_scored(output_dir):
    present = {c: Path(f"/lab/output/demo_4_5_transcripts/{c}/mcp-contracts") for c in CLIENTS if Path(f"/lab/output/demo_4_5_transcripts/{c}/mcp-contracts").exists()}
    if not present:
        pytest.skip("no transcripts deposited yet")
    result = {c: contracts.score_dir(d) for c, d in present.items()}
    (output_dir / "demo_4_5_bench.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
