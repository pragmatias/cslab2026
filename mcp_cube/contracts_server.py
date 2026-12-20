"""MCP server over the three fictional SLA contracts (profile mcp-contracts): the contract arm of part 04.

Three tools, read-only, no network and no database: list the contracts, read one, search a word.
It stands in for the knowledge-graph arm that the host cannot run (claim C65): an agent reads the
same documents a graph index would have been built from.
"""
import os
from pathlib import Path

from fastmcp import FastMCP

DOCS = Path(os.environ.get("CONTRACTS_DIR", "/data/unstructured_docs"))
mcp = FastMCP("contracts")


def _files() -> dict[str, Path]:
    return {p.stem.removeprefix("contrat_"): p for p in sorted(DOCS.glob("contrat_*.md"))}


@mcp.tool
def list_contracts() -> list[str]:
    """Names of the available SLA contracts."""
    return list(_files())


@mcp.tool
def read_contract(name: str) -> str:
    """Full text of one contract, by name as returned by list_contracts."""
    files = _files()
    if name not in files:
        return f"unknown contract {name!r}; available: {', '.join(files)}"
    return files[name].read_text(encoding="utf-8")


@mcp.tool
def search_contracts(query: str) -> list[dict]:
    """Lines containing the query (case-insensitive), with the contract they come from."""
    q = query.lower()
    return [{"contract": name, "line": line.strip()}
            for name, p in _files().items() for line in p.read_text(encoding="utf-8").splitlines()
            if q in line.lower()]


if __name__ == "__main__":
    mcp.run(transport="http", host="0.0.0.0", port=int(os.environ.get("MCP_CONTRACTS_PORT", "8082")))
