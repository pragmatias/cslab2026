"""Projects the Cube model, the contracts and the partial-refund orders into Oxigraph (N-Triples).

Run in the ingestion image (PyYAML, psycopg2, requests):
  docker compose --profile governance-run run --rm --entrypoint python om-ingest /lab/governance/sync_to_oxigraph.py
Caps come from the text of the contracts, not from tests/truth.py (the test compares the two).
"""
import glob
import os
import re

import psycopg2
import requests
import yaml

OXIGRAPH = os.environ.get("OXIGRAPH_URL", "http://localhost:7878")
S = "https://cslab.example/onto#"
D = "https://cslab.example/data/"
XSD = "http://www.w3.org/2001/XMLSchema#"
RDF_TYPE = "<http://www.w3.org/1999/02/22-rdf-syntax-ns#type>"
REF = re.compile(r"\{(?:([a-z_]+)\.)?([a-z_]+)\}")


def iri(kind: str, name: str) -> str:
    return f"<{D}{kind}/{name}>"


def lit(value, datatype: str | None = None) -> str:
    text = str(value).replace("\\", "\\\\").replace('"', '\\"')
    return f'"{text}"^^<{XSD}{datatype}>' if datatype else f'"{text}"'


# region: cube_triples
def cube_triples(model_dir: str) -> list[str]:
    """Cubes, measures, definedIn, dependsOn (references {m} and {cube.m}) and readsTable (gold.<table>)."""
    out, measures = [], {}
    cubes = []
    for path in sorted(glob.glob(f"{model_dir}/cubes/*.yml")):
        text = re.sub(r"^\{%.*%\}\s*$", "", open(path).read(), flags=re.M)  # Jinja env switches
        cubes += yaml.safe_load(text)["cubes"]
    for cube in cubes:
        c = iri("cube", cube["name"])
        out.append(f"{c} {RDF_TYPE} <{S}Cube> .")
        if cube.get("sql_table"):
            out.append(f"{c} <{S}readsTable> {iri('table', cube['sql_table'].split('.')[-1])} .")
        for m in cube.get("measures", []):
            measures[(cube["name"], m["name"])] = m
    for (cname, mname), m in measures.items():
        node = iri("metric", f"{cname}.{mname}")
        out.append(f"{node} {RDF_TYPE} <{S}Metric> .")
        out.append(f"{node} <{S}definedIn> {iri('cube', cname)} .")
        sql = " ".join([str(m.get("sql", ""))] + [f["sql"] for f in m.get("filters", [])])
        for table in set(re.findall(r"gold\.([a-z_]+)", sql)):
            out.append(f"{node} <{S}readsTable> {iri('table', table)} .")
        for ref_cube, ref_member in REF.findall(sql):
            if ref_cube == "" and ref_member == "CUBE":
                continue
            target = (ref_cube or cname, ref_member)
            if target in measures and target != (cname, mname):
                out.append(f"{node} <{S}dependsOn> {iri('metric', '.'.join(target))} .")
    return out
# endregion: cube_triples


# region: contract_triples
def contract_triples(docs_dir: str) -> list[str]:
    """One Contract per contrat_<code>.md; the cap is read from article 2 ('ne peut pas dépasser 5 %')."""
    out = []
    for path in sorted(glob.glob(f"{docs_dir}/contrat_*.md")):
        text = open(path).read()
        code = re.search(r"code (SLA-\d+H)", text).group(1)
        article2 = text.split("## Article 2")[1].split("## Article 3")[0]
        cap = int(re.search(r"dépasser (\d+) %", article2).group(1)) / 100
        node = iri("contract", code)
        out += [f"{node} {RDF_TYPE} <{S}Contract> .", f"{node} <{S}slaCode> {lit(code)} .",
                f"{node} <{S}partialRefundCap> {lit(f'{cap:.2f}', 'decimal')} ."]
    return out
# endregion: contract_triples


# region: order_triples
def order_triples() -> list[str]:
    """Orders with status partial_refund, with the amounts the clause compares (internal tests flagged, not dropped)."""
    conn = psycopg2.connect(host="localhost", dbname="warehouse", user="role_global",
                            password=os.environ["PG_GLOBAL_PASSWORD"])
    cur = conn.cursor()
    cur.execute("""SELECT o.order_id, c.sla_code, o.items_gross_amount, o.refunded_amount, o.is_internal_test
                   FROM gold.fct_orders o JOIN gold.dim_customers c USING (customer_id)
                   WHERE o.status = 'partial_refund'""")
    out = []
    for order_id, sla, gross, refunded, internal in cur.fetchall():
        node = iri("order", order_id)
        out += [f"{node} {RDF_TYPE} <{S}Order> .", f"{node} <{S}customerSla> {lit(sla)} .",
                f"{node} <{S}grossItemsAmount> {lit(gross, 'decimal')} .",
                f"{node} <{S}refundedAmount> {lit(refunded, 'decimal')} .",
                f"{node} <{S}isInternalTest> {lit(str(internal).lower(), 'boolean')} ."]
    return out
# endregion: order_triples


def load(triples: list[str], content_type: str = "application/n-triples") -> None:
    r = requests.post(f"{OXIGRAPH}/store?default", data="\n".join(triples).encode(),
                      headers={"Content-Type": content_type}, timeout=300)
    if not r.ok:
        raise RuntimeError(f"Oxigraph {r.status_code}: {r.text[:300]}")


if __name__ == "__main__":
    requests.post(f"{OXIGRAPH}/update", data="CLEAR ALL", headers={"Content-Type": "application/sparql-update"},
                  timeout=60).raise_for_status()
    load([open("/lab/governance/ontology.ttl").read()], "text/turtle")
    parts = {"cube": cube_triples("/lab/cube/model"), "contract": contract_triples("/data/unstructured_docs"),
             "order": order_triples()}
    for name, triples in parts.items():
        load(triples)
        print(f"{name}: {len(triples)} triples")
