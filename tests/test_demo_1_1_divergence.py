"""Demo 1.1: replays the illustrative example examples/demo_1_1_divergence.py (no claim).
It must run, write its output, and every naive query must miss the reference pair."""
import demo_1_1_divergence


def test_every_naive_query_drifts(output_dir):
    result = demo_1_1_divergence.run(output_dir)
    assert len(result["queries"]) == 4
    for label, r in result["queries"].items():
        assert (r["net_revenue"], r["aov_net"]) != (result["reference"]["net_revenue"], result["reference"]["aov_net"]), label
