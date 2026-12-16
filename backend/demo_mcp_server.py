import argparse
from typing import Annotated

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import StringConstraints

from backend.invoice_policy import PolicyPassage, search_policy


server = FastMCP("Northstar invoice demo", host="127.0.0.1", port=9000, stateless_http=True, json_response=True)
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
SUPPLIERS = {"meridian office supplies": "DEMO-001", "harbor paper co": "DEMO-002"}


@server.tool(annotations=READ_ONLY)
def lookup_invoice_policy(query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]) -> list[PolicyPassage]:
    """Find cited passages in the fictional invoice policy. An empty list means no match."""
    return search_policy(query)


@server.tool(annotations=READ_ONLY)
def lookup_supplier(supplier_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]) -> dict:
    """Check whether a supplier is in the synthetic demo directory by exact name."""
    supplier_id = SUPPLIERS.get(supplier_name.casefold())
    return {"found": supplier_id is not None, "supplier_id": supplier_id}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Serve synthetic invoice tools on localhost.")
    parser.add_argument("--port", type=int, default=9000)
    server.settings.port = parser.parse_args().port
    server.run(transport="streamable-http")
