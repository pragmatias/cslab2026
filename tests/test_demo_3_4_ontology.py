"""Demo 3.4 - The ontology loaded in Oxigraph is the file, and the projection speaks only its vocabulary.

Replays examples/demo_3_4_ontology.py (no claim of its own; the answers the graph gives are C63 and
C68, demo 3.5). Asserted: Oxigraph holds exactly the classes and properties ontology.ttl declares;
every class a projected node carries and every property it uses is declared there; the cubes, metrics,
contracts and orders were projected. Not asserted: the nodes a property points to without the type of
its range (RDFS infers that type, it forbids nothing), recorded as observed.
"""
import pytest

import demo_3_4_ontology


@pytest.fixture(scope="module")
def result(output_dir) -> dict:
    return demo_3_4_ontology.run(output_dir)


def test_oxigraph_holds_the_declared_vocabulary(result):
    assert result["declared_in_file"]["classes"], "no class parsed from ontology.ttl"
    assert result["declared_in_oxigraph"] == result["declared_in_file"]


def test_projection_uses_only_declared_terms(result):
    declared = result["declared_in_file"]
    assert set(result["nodes_by_class"]) <= set(declared["classes"]), result["nodes_by_class"]
    properties = set(declared["object_properties"]) | set(declared["datatype_properties"])
    assert set(result["triples_by_property"]) <= properties, result["triples_by_property"]
    for cls in ("Cube", "Metric", "Contract", "Order"):
        assert result["nodes_by_class"].get(cls, 0) > 0, cls
