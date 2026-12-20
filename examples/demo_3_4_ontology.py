"""Demo 3.4 - The ontology of the lab, as Oxigraph holds it after governance/sync_to_oxigraph.py.

The vocabulary declared in governance/ontology.ttl (classes, object and datatype properties) is read
from the file, then from Oxigraph. The projection (cubes, metrics, contracts, orders) is read back:
the classes its nodes carry, the properties it uses, the number of nodes per class. RDFS domains
and ranges infer a type, they forbid nothing: the nodes a property points to without the type of its
range are counted, as observed. Replayed by tests/test_demo_3_4_ontology.py.
"""
import json
import re
from pathlib import Path

import clients

ONTOLOGY = Path("/lab/governance/ontology.ttl")
S = "https://cslab.example/onto#"
KINDS = {"Class": "classes", "ObjectProperty": "object_properties", "DatatypeProperty": "datatype_properties"}

# region: queries
PREFIXES = """PREFIX s: <https://cslab.example/onto#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
"""
VOCABULARY = PREFIXES + """SELECT ?term ?kind WHERE {
  VALUES ?kind { owl:Class owl:ObjectProperty owl:DatatypeProperty }
  ?term a ?kind . FILTER(STRSTARTS(STR(?term), STR(s:)))
}"""
NODES_BY_CLASS = PREFIXES + """SELECT ?class (COUNT(?node) AS ?n) WHERE {
  ?node a ?class . FILTER(STRSTARTS(STR(?node), "https://cslab.example/data/"))
} GROUP BY ?class"""
PROPERTIES_USED = PREFIXES + """SELECT ?p (COUNT(*) AS ?n) WHERE {
  ?node ?p ?o . FILTER(STRSTARTS(STR(?node), "https://cslab.example/data/") && ?p != rdf:type)
} GROUP BY ?p"""
RANGE_UNTYPED = PREFIXES + """SELECT ?p (COUNT(DISTINCT ?o) AS ?n) WHERE {
  ?p a owl:ObjectProperty ; rdfs:range ?range . ?node ?p ?o . FILTER NOT EXISTS { ?o a ?range }
} GROUP BY ?p"""
# endregion: queries


def declared_in_file() -> dict[str, list[str]]:
    """Terms declared in ontology.ttl, by kind (one 's:Term a owl:Kind' per declaration)."""
    out = {v: [] for v in KINDS.values()}
    for term, kind in re.findall(r"^s:(\w+)\s+a owl:(\w+)", ONTOLOGY.read_text(encoding="utf-8"), flags=re.M):
        out[KINDS[kind]].append(term)
    return {k: sorted(v) for k, v in out.items()}


def short(iri: str) -> str:
    return iri.rsplit("#", 1)[-1]


def run(output: Path) -> dict:
    in_store = {v: [] for v in KINDS.values()}
    for row in clients.sparql(VOCABULARY):
        in_store[KINDS[short(row["kind"])]].append(short(row["term"]))
    result = {
        "declared_in_file": declared_in_file(),
        "declared_in_oxigraph": {k: sorted(v) for k, v in in_store.items()},
        "nodes_by_class": dict(sorted((short(r["class"]), int(r["n"])) for r in clients.sparql(NODES_BY_CLASS))),
        "triples_by_property": dict(sorted((short(r["p"]), int(r["n"])) for r in clients.sparql(PROPERTIES_USED))),
        "objects_without_range_type": dict(sorted((short(r["p"]), int(r["n"])) for r in clients.sparql(RANGE_UNTYPED))),
    }
    (output / "demo_3_4_ontology.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    print(json.dumps(run(Path("/lab/output")), indent=2, ensure_ascii=False))
