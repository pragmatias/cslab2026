"""Streamlit comparator of the cslab lab: one page, three data paths, the same two indicators.

  1. SQL on gold      (scenario A: the rules are written in this file, once more)
  2. Cube SQL API     (scenario B, Postgres protocol, MEASURE())
  3. Cube REST API    (scenario B, JSON query, JWT)
Two profiles: global (every country) and manager_fr (PostgreSQL RLS in mode 1, Cube access_policy in modes 2 and 3).
Each answer shows the query actually sent, the identity used, and whether it was computed now or read from
Streamlit's cache (st.cache_data, 10 min; the sidebar button clears it).
"""
import json
import os
import time
from datetime import datetime

import jwt
import psycopg2
import requests
import streamlit as st

COUNTRIES = ["(tous)", "FR", "DE", "ES", "US"]
MODES = ["1 - SQL sur la gold", "2 - Cube SQL API", "3 - Cube REST"]
# region: profiles
PROFILES = {
    "global": {"pg_user": "role_global", "pg_password": "PG_GLOBAL_PASSWORD",
               "cube_user": "cube_global", "cube_password": "CUBE_SQL_GLOBAL_PASSWORD",
               "jwt": {"role": "global"}},
    "manager_fr": {"pg_user": "role_manager_fr", "pg_password": "PG_MANAGER_FR_PASSWORD",
                   "cube_user": "cube_manager_fr", "cube_password": "CUBE_SQL_MANAGER_FR_PASSWORD",
                   "jwt": {"role": "manager_fr", "country": "FR"}},
}
# endregion: profiles

# region: gold_sql
GOLD_SQL = """
SELECT sum(paid_amount - refunded_amount) FILTER (WHERE NOT is_internal_test)            AS net_revenue,
       sum(paid_amount - refunded_amount) FILTER (WHERE NOT is_internal_test)
         / count(*) FILTER (WHERE NOT is_cancelled AND NOT is_internal_test)              AS aov_net
FROM gold.fct_orders
WHERE (%(country)s IS NULL OR country = %(country)s)
"""
# endregion: gold_sql


def _num(v):
    return None if v is None else float(v)


def _answer(values, started, **shown):
    """Values plus what the page shows about how they were obtained."""
    return {"values": tuple(_num(v) for v in values), "computed_at": time.time(),
            "ms": round((time.perf_counter() - started) * 1000), **shown}


@st.cache_data(ttl=600, show_spinner="Requête en cours…")
def gold(country, profile):
    p, started = PROFILES[profile], time.perf_counter()
    with psycopg2.connect(host=os.environ.get("PGHOST", "localhost"), port=5432, dbname="warehouse",
                          user=p["pg_user"], password=os.environ[p["pg_password"]]) as conn:
        with conn.cursor() as cur:
            sent = cur.mogrify(GOLD_SQL, {"country": country}).decode()
            cur.execute(GOLD_SQL, {"country": country})
            row = cur.fetchone()
    return _answer(row, started, identity=f"PostgreSQL {p['pg_user']}@localhost:5432/warehouse",
                   blocks=[("SQL envoyé à PostgreSQL", sent.strip(), "sql")])


@st.cache_data(ttl=600, show_spinner="Requête en cours…")
def cube_sql(country, profile):
    p, started = PROFILES[profile], time.perf_counter()
    sql = "SELECT MEASURE(net_revenue), MEASURE(aov_net) FROM commerce_metrics"
    params = None
    if country:
        sql += " WHERE country = %s"
        params = (country,)
    port = int(os.environ.get("CUBE_SQL_PORT", "15432"))
    with psycopg2.connect(host=os.environ.get("PGHOST", "localhost"), port=port,
                          dbname="cube", user=p["cube_user"], password=os.environ[p["cube_password"]]) as conn:
        with conn.cursor() as cur:
            sent = cur.mogrify(sql, params).decode()
            cur.execute(sql, params)
            row = cur.fetchone()
    return _answer(row, started, identity=f"Cube SQL API {p['cube_user']}@localhost:{port}",
                   blocks=[("SQL envoyé à la SQL API de Cube", sent, "sql")])


@st.cache_data(ttl=600, show_spinner="Requête en cours…")
def cube_rest(country, profile):
    p, started = PROFILES[profile], time.perf_counter()
    query = {"measures": ["commerce_metrics.net_revenue", "commerce_metrics.aov_net"]}
    if country:
        query["filters"] = [{"member": "commerce_metrics.country", "operator": "equals", "values": [country]}]
    token = jwt.encode(p["jwt"], os.environ["CUBEJS_API_SECRET"], algorithm="HS256")
    base = os.environ.get("CUBE_API_URL", "http://localhost:4000") + "/cubejs-api/v1"
    for _ in range(120):
        body = requests.post(f"{base}/load", json={"query": query}, headers={"Authorization": token}, timeout=120).json()
        if body.get("error") != "Continue wait":
            break
    if "error" in body:
        raise RuntimeError(f"Cube a refusé la requête : {body['error']}")
    row = body["data"][0] if body.get("data") else {}
    values = (row.get("commerce_metrics.net_revenue"), row.get("commerce_metrics.aov_net"))
    # The SQL Cube generates for the same query and the same token (policies applied), read from /v1/sql.
    gen = requests.post(f"{base}/sql", json={"query": query}, headers={"Authorization": token}, timeout=60).json()
    generated = gen.get("sql", {}).get("sql", ["(indisponible)"])[0]
    return _answer(values, started, identity=f"Cube REST, JWT {json.dumps(p['jwt'])}",
                   blocks=[("Requête JSON envoyée à /v1/load", json.dumps(query, indent=2), "json"),
                           ("SQL généré par Cube pour PostgreSQL (/v1/sql)", generated, "sql")])


st.title("cslab - même indicateur, trois chemins")
if st.sidebar.button("Vider le cache"):
    st.cache_data.clear()
profile = st.sidebar.selectbox("Profil", list(PROFILES))
mode = st.radio("Chemin", MODES)
choice = st.selectbox("Pays", COUNTRIES)
country = None if choice == "(tous)" else choice

run_started = time.time()
answer = {MODES[0]: gold, MODES[1]: cube_sql, MODES[2]: cube_rest}[mode](country, profile)
net_revenue, aov_net = answer["values"]
st.metric("net_revenue", "-" if net_revenue is None else f"{net_revenue:.2f}")
st.metric("aov_net", "-" if aov_net is None else f"{aov_net:.2f}")

at = datetime.fromtimestamp(answer["computed_at"]).strftime("%H:%M:%S")
if answer["computed_at"] >= run_started:
    st.success(f"{mode} · profil {profile} · pays {choice} - calculé maintenant ({at}, {answer['ms']} ms)")
else:
    st.info(f"{mode} · profil {profile} · pays {choice} - lu dans le cache de Streamlit (calculé à {at})")
st.caption(f"Identité : {answer['identity']}")
for title, text, lang in answer["blocks"]:
    with st.expander(title, expanded=True):
        st.code(text, language=lang)
