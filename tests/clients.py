"""Clients shared by tests/ and examples/: PostgreSQL (gold), Cube SQL API and REST, Superset, Metabase,
OpenMetadata, Oxigraph and the MCP servers.

Nothing here computes a business metric: every number comes from the tool being queried, or from
tests/truth.py, which never imports this module.
"""
import json
import os
import time
from decimal import ROUND_HALF_UP, Decimal

import jwt
import psycopg2
import requests

PGHOST = os.environ.get("PGHOST", "localhost")
CUBE_API_URL = os.environ.get("CUBE_API_URL", "http://localhost:4000")
CUBE_SQL_PORT = int(os.environ.get("CUBE_SQL_PORT", "15432"))
PG_PASSWORDS = {"role_global": "PG_GLOBAL_PASSWORD", "role_manager_fr": "PG_MANAGER_FR_PASSWORD",
                "dbt_owner": "DBT_PASSWORD", "role_bench_silver": "PG_GLOBAL_PASSWORD"}
CUBE_SQL_PASSWORDS = {"cube_global": "CUBE_SQL_GLOBAL_PASSWORD", "cube_manager_fr": "CUBE_SQL_MANAGER_FR_PASSWORD"}
SECURITY_CONTEXTS = {"global": {"role": "global"}, "manager_fr": {"role": "manager_fr", "country": "FR"}}


def cents(value) -> Decimal:
    """Round any numeric-looking value to the cent (half up), as Decimal."""
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def gold(role: str = "role_global"):
    """Connection to the warehouse as one of the login roles (scenario A: SQL on gold)."""
    return psycopg2.connect(host=PGHOST, port=5432, dbname="warehouse", user=role,
                            password=os.environ[PG_PASSWORDS[role]])


def cube_sql(user: str = "cube_global", password: str | None = None):
    """Connection to Cube's SQL API (Postgres protocol): the views appear as tables."""
    return psycopg2.connect(host=PGHOST, port=CUBE_SQL_PORT, dbname="cube", user=user,
                            password=password if password is not None else os.environ[CUBE_SQL_PASSWORDS[user]])


def query(conn, sql: str, params=None) -> list[tuple]:
    with conn.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def cube_token(profile: str = "global") -> str:
    """JWT for Cube's REST API: its payload becomes the security context."""
    return jwt.encode(SECURITY_CONTEXTS[profile], os.environ["CUBEJS_API_SECRET"], algorithm="HS256")


def cube_load(q: dict, profile: str = "global", retries: int = 120, base_url: str | None = None,
              full: bool = False):
    """/cubejs-api/v1/load, waiting while Cube answers 'Continue wait'; returns the data rows."""
    headers = {"Authorization": cube_token(profile)}
    for _ in range(retries):
        r = requests.post(f"{base_url or CUBE_API_URL}/cubejs-api/v1/load", json={"query": q}, headers=headers, timeout=120)
        body = r.json()
        if body.get("error") == "Continue wait":
            time.sleep(0.5)
            continue
        if r.status_code >= 400:
            raise RuntimeError(f"{r.status_code} {body}")
        return body if full else body["data"]
    raise TimeoutError("Cube kept answering 'Continue wait'")


def cube_generated_sql(q: dict, profile: str = "global") -> str:
    """The SQL Cube generates for a query (/cubejs-api/v1/sql)."""
    r = requests.post(f"{CUBE_API_URL}/cubejs-api/v1/sql", json={"query": q},
                      headers={"Authorization": cube_token(profile)}, timeout=60)
    r.raise_for_status()
    return r.json()["sql"]["sql"][0]


# Cube's SQL API as the BI tools see it (they run in the host network too).
CUBE_SQL_DETAILS = {"host": "localhost", "port": CUBE_SQL_PORT, "dbname": "cube", "user": "cube_global"}


class Superset:
    """Minimal Superset REST client: log in, register Cube's SQL API as a database, run SQL Lab queries."""

    def __init__(self, url: str | None = None):
        self.url = url or os.environ.get("SUPERSET_URL", "http://localhost:8088")
        self.http = requests.Session()
        login = self.http.post(f"{self.url}/api/v1/security/login", timeout=30, json={
            "username": "admin", "password": os.environ["SUPERSET_ADMIN_PASSWORD"], "provider": "db", "refresh": True})
        login.raise_for_status()
        self.http.headers["Authorization"] = "Bearer " + login.json()["access_token"]

    def database_id(self, name: str, user: str = "cube_global", password: str | None = None) -> int:
        """Create the database entry if needed (SQLAlchemy URI of Cube's SQL API) and return its id."""
        found = self.http.get(f"{self.url}/api/v1/database/", timeout=30, params={
            "q": json.dumps({"filters": [{"col": "database_name", "opr": "eq", "value": name}]})})
        found.raise_for_status()
        if found.json()["count"]:
            return found.json()["result"][0]["id"]
        pwd = password if password is not None else os.environ[CUBE_SQL_PASSWORDS[user]]
        uri = f"postgresql+psycopg2://{user}:{pwd}@localhost:{CUBE_SQL_PORT}/cube"
        created = self.http.post(f"{self.url}/api/v1/database/", timeout=60, json={
            "database_name": name, "sqlalchemy_uri": uri, "expose_in_sqllab": True})
        if created.status_code >= 400:
            raise RuntimeError(f"{created.status_code} {created.text[:500]}")
        return created.json()["id"]

    def gold_database_id(self) -> int:
        """Database entry on the gold schema (scenario A: the rule is written in the BI tool, over PostgreSQL)."""
        name = "gold-sql"
        found = self.http.get(f"{self.url}/api/v1/database/", timeout=30, params={
            "q": json.dumps({"filters": [{"col": "database_name", "opr": "eq", "value": name}]})})
        found.raise_for_status()
        if found.json()["count"]:
            return found.json()["result"][0]["id"]
        uri = f"postgresql+psycopg2://role_global:{os.environ['PG_GLOBAL_PASSWORD']}@localhost:5432/warehouse"
        created = self.http.post(f"{self.url}/api/v1/database/", timeout=60, json={
            "database_name": name, "sqlalchemy_uri": uri, "expose_in_sqllab": True})
        if created.status_code >= 400:
            raise RuntimeError(f"{created.status_code} {created.text[:500]}")
        return created.json()["id"]

    def set_virtual_dataset(self, database_id: int, name: str, sql: str) -> int:
        """Create the virtual dataset `name`, or replace its SQL; returns its id."""
        found = self.http.get(f"{self.url}/api/v1/dataset/", timeout=30, params={
            "q": json.dumps({"filters": [{"col": "table_name", "opr": "eq", "value": name}]})})
        found.raise_for_status()
        if found.json()["count"]:
            ds_id = found.json()["result"][0]["id"]
            r = self.http.put(f"{self.url}/api/v1/dataset/{ds_id}", timeout=60, json={"sql": sql})
        else:
            r = self.http.post(f"{self.url}/api/v1/dataset/", timeout=60, json={
                "database": database_id, "schema": "gold", "table_name": name, "sql": sql})
        if r.status_code >= 400:
            raise RuntimeError(f"{r.status_code} {r.text[:500]}")
        return ds_id if found.json()["count"] else r.json()["id"]

    def dataset_sql(self, dataset_id: int) -> str:
        r = self.http.get(f"{self.url}/api/v1/dataset/{dataset_id}", timeout=30)
        r.raise_for_status()
        return r.json()["result"]["sql"]

    def sql(self, database_id: int, sql: str) -> list[dict]:
        """Run a synchronous SQL Lab query and return its rows."""
        r = self.http.post(f"{self.url}/api/v1/sqllab/execute/", timeout=180, json={
            "database_id": database_id, "sql": sql, "runAsync": False, "select_as_cta": False})
        if r.status_code >= 400:
            raise RuntimeError(f"{r.status_code} {r.text[:500]}")
        return r.json()["data"]


class Metabase:
    """Minimal Metabase REST client: session, database on Cube's SQL API, native queries (/api/dataset)."""

    def __init__(self, url: str | None = None):
        self.url = url or os.environ.get("METABASE_URL", "http://localhost:3000")
        self.http = requests.Session()
        login = self.http.post(f"{self.url}/api/session", timeout=30, json={
            "username": os.environ["METABASE_ADMIN_EMAIL"], "password": os.environ["METABASE_ADMIN_PASSWORD"]})
        login.raise_for_status()
        self.http.headers["X-Metabase-Session"] = login.json()["id"]

    def database_id(self, name: str, user: str = "cube_global", password: str | None = None) -> int:
        dbs = self.http.get(f"{self.url}/api/database", timeout=30)
        dbs.raise_for_status()
        for db in dbs.json()["data"]:
            if db["name"] == name:
                return db["id"]
        details = dict(CUBE_SQL_DETAILS, user=user, ssl=False,
                       password=password if password is not None else os.environ[CUBE_SQL_PASSWORDS[user]])
        created = self.http.post(f"{self.url}/api/database", timeout=120, json={
            "engine": "postgres", "name": name, "details": details, "is_full_sync": False})
        if created.status_code >= 400:
            raise RuntimeError(f"{created.status_code} {created.text[:500]}")
        return created.json()["id"]

    def sql(self, database_id: int, sql: str) -> list[list]:
        """Run a native query and return its rows (lists, in column order)."""
        r = self.http.post(f"{self.url}/api/dataset", timeout=180, json={
            "database": database_id, "type": "native", "native": {"query": sql}})
        body = r.json()
        if r.status_code >= 400 or body.get("status") == "failed":
            raise RuntimeError(f"{r.status_code} {str(body.get('error', body))[:500]}")
        return body["data"]["rows"]

    def gold_database_id(self) -> int:
        """Database entry on the gold schema (scenario A), connected as role_global."""
        name = "gold-sql"
        dbs = self.http.get(f"{self.url}/api/database", timeout=30)
        dbs.raise_for_status()
        for db in dbs.json()["data"]:
            if db["name"] == name:
                return db["id"]
        details = {"host": "localhost", "port": 5432, "dbname": "warehouse", "user": "role_global", "ssl": False,
                   "password": os.environ["PG_GLOBAL_PASSWORD"]}
        created = self.http.post(f"{self.url}/api/database", timeout=120, json={
            "engine": "postgres", "name": name, "details": details, "is_full_sync": False})
        if created.status_code >= 400:
            raise RuntimeError(f"{created.status_code} {created.text[:500]}")
        return created.json()["id"]

    def set_card(self, database_id: int, name: str, sql: str) -> int:
        """Create the saved native question `name`, or replace its SQL; returns its id."""
        query = {"type": "native", "database": database_id, "native": {"query": sql}}
        cards = self.http.get(f"{self.url}/api/card", timeout=30)
        cards.raise_for_status()
        for card in cards.json():
            if card["name"] == name:
                r = self.http.put(f"{self.url}/api/card/{card['id']}", timeout=60, json={"dataset_query": query})
                if r.status_code >= 400:
                    raise RuntimeError(f"{r.status_code} {r.text[:500]}")
                return card["id"]
        r = self.http.post(f"{self.url}/api/card", timeout=60, json={
            "name": name, "dataset_query": query, "display": "table", "visualization_settings": {}})
        if r.status_code >= 400:
            raise RuntimeError(f"{r.status_code} {r.text[:500]}")
        return r.json()["id"]

    def run_card(self, card_id: int, with_cache_flag: bool = False):
        """Run a saved question; rows, or (rows, cached) where cached is Metabase's `cached` timestamp or None."""
        r = self.http.post(f"{self.url}/api/card/{card_id}/query", timeout=180)
        body = r.json()
        if r.status_code >= 400 or body.get("status") == "failed":
            raise RuntimeError(f"{r.status_code} {str(body.get('error', body))[:500]}")
        return (body["data"]["rows"], body.get("cached")) if with_cache_flag else body["data"]["rows"]

    def set_cache_policy(self, strategy: dict) -> None:
        """Instance-wide (root) cache policy of Metabase."""
        r = self.http.put(f"{self.url}/api/cache", timeout=30, json={"model": "root", "model_id": 0, "strategy": strategy})
        if r.status_code >= 400:
            raise RuntimeError(f"{r.status_code} {r.text[:300]}")


class OpenMetadata:
    """REST client of OpenMetadata (profile governance): login as the lab admin, then JSON calls."""

    def __init__(self, base: str | None = None):
        import base64
        self.base = (base or os.environ.get("OM_URL", "http://localhost:8585")) + "/api/v1"
        body = {"email": "admin@cslab.org", "password": base64.b64encode(b"admin").decode()}
        token = requests.post(f"{self.base}/users/login", json=body, timeout=30).json()["accessToken"]
        self.headers = {"Authorization": f"Bearer {token}"}

    def get(self, path: str, **params) -> dict:
        r = requests.get(f"{self.base}/{path}", headers=self.headers, params=params, timeout=60)
        r.raise_for_status()
        return r.json()

    def post(self, path: str, body: dict) -> requests.Response:
        return requests.post(f"{self.base}/{path}", headers=self.headers, json=body, timeout=60)

    def delete(self, path: str, **params) -> requests.Response:
        return requests.delete(f"{self.base}/{path}", headers=self.headers, params=params, timeout=60)


def sparql(query: str, base: str | None = None) -> list[dict]:
    """Runs a SPARQL SELECT on Oxigraph and returns the bindings as {variable: value}."""
    r = requests.post(f"{base or os.environ.get('OXIGRAPH_URL', 'http://localhost:7878')}/query", data=query.encode(),
                      headers={"Content-Type": "application/sparql-query",
                               "Accept": "application/sparql-results+json"}, timeout=120)
    r.raise_for_status()
    return [{k: v["value"] for k, v in b.items()} for b in r.json()["results"]["bindings"]]


class McpSession:
    """Minimal MCP client over streamable HTTP: initialize, tools/list, tools/call (JSON-RPC, one SSE event per answer)."""

    HEADERS = {"content-type": "application/json", "accept": "application/json, text/event-stream"}

    def __init__(self, url: str = "http://localhost:8081/mcp"):
        self.url, self.sid, self.n = url, None, 0
        r = self._post({"jsonrpc": "2.0", "id": self._id(), "method": "initialize",
                        "params": {"protocolVersion": "2025-06-18", "capabilities": {},
                                   "clientInfo": {"name": "cslab-tests", "version": "1"}}})
        self.sid = r.headers.get("mcp-session-id")
        self._post({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _id(self) -> int:
        self.n += 1
        return self.n

    def _post(self, body: dict):
        headers = dict(self.HEADERS, **({"mcp-session-id": self.sid} if self.sid else {}))
        r = requests.post(self.url, json=body, headers=headers, timeout=180)
        r.raise_for_status()
        return r

    def _result(self, method: str, params: dict | None = None) -> dict:
        r = self._post({"jsonrpc": "2.0", "id": self._id(), "method": method, "params": params or {}})
        r.encoding = "utf-8"  # text/event-stream carries no charset; requests would guess latin-1
        data = next(line[6:] for line in r.text.splitlines() if line.startswith("data: "))
        return json.loads(data)["result"]

    def tools(self) -> list[dict]:
        """tools/list: name, description and inputSchema of each tool."""
        return self._result("tools/list")["tools"]

    def tool_names(self) -> list[str]:
        return [t["name"] for t in self.tools()]

    def call(self, tool: str, arguments: dict):
        """Returns the decoded JSON text the tool answered, or the text itself when it is not JSON."""
        result = self._result("tools/call", {"name": tool, "arguments": arguments})
        assert not result.get("isError"), result
        text = result["content"][0]["text"]
        try:
            return json.loads(text)
        except ValueError:
            return text  # a tool that answers plain text (read_contract)
