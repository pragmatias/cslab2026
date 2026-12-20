"""Demo 3.5 - Contract/practice gap: which partial refunds exceed the cap written in the contract of the customer's SLA?

The SPARQL query (governance/queries/refund_cap_breaches.rq) runs on the Oxigraph projection loaded by
governance/sync_to_oxigraph.py, where the caps were parsed from the text of the contracts. The reference value
is tests/truth.py: caps written by hand, orders read from the CSV files, no SPARQL, no PostgreSQL.
Output: output/demo_3_5_contract_gap.json.
"""
import json
from collections import Counter
from pathlib import Path

import clients
import truth

QUERY = Path("/lab/governance/queries/refund_cap_breaches.rq")


def test_refund_cap_breaches(output_dir):
    rows = clients.sparql(QUERY.read_text())
    found = sorted(r["order"].rsplit("/", 1)[-1] for r in rows)
    expected = truth.refund_cap_breaches()
    by_sla = dict(sorted(Counter(r["sla"] for r in rows).items()))
    result = {"checked_by_truth": expected["checked"], "breaches_sparql": len(found),
              "breaches_truth": len(expected["breaches"]), "by_sla_sparql": by_sla,
              "by_sla_truth": expected["by_sla"], "same_orders": found == expected["breaches"]}
    (output_dir / "demo_3_5_contract_gap.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    assert found == expected["breaches"], result
    assert by_sla == expected["by_sla"], result
