import json
import unittest
from contextlib import asynccontextmanager
from unittest.mock import patch

import httpx
from fastapi import HTTPException
from fastapi.testclient import TestClient
from mcp.client.streamable_http import streamable_http_client

from backend.demo_mcp_server import server
from backend.main import app
from backend.mcp_tools import call_tool, list_tools
from backend.test_chat import sample_pdf


class InvoicePolicyTests(unittest.TestCase):
    def test_exception_keeps_policy_citation_after_approval(self):
        with TestClient(app) as client:
            source = sample_pdf("Invoice number: DEMO-1", "Supplier: Meridian", "Date: 2025-01-02",
                                "Currency: INR", "Subtotal: 100", "GST: 0", "Total: 110")
            uploaded = client.post("/api/pdf/extract", content=source, headers={"Content-Type": "application/pdf"})
            uploaded.raise_for_status()
            input_text = "\n\n".join(page["text"] for page in uploaded.json()["pages"])
            response = client.post("/api/run", json={
                "nodes": [
                    {"id": "in", "kind": "input", "label": "Input", "value": input_text},
                    {"id": "extract", "kind": "invoice_extract", "label": "Extract"},
                    {"id": "check", "kind": "invoice_check", "label": "Check", "policy": "lexical"},
                    {"id": "pass", "kind": "output", "label": "Valid"},
                    {"id": "review", "kind": "approval", "label": "Review"},
                    {"id": "approved", "kind": "output", "label": "Approved"},
                ],
                "edges": [
                    {"source": "in", "target": "extract"}, {"source": "extract", "target": "check"},
                    {"source": "check", "target": "pass", "port": "true"},
                    {"source": "check", "target": "review", "port": "false"},
                    {"source": "review", "target": "approved"},
                ],
            })
            response.raise_for_status()
            run = response.json()
            self.assertEqual(run["outputs"], [])
            review = client.post(f"/api/run/{run['approval_token']}/review", json={"decision": "approve"})
            review.raise_for_status()
            record = review.json()["outputs"][0]["value"]
            self.assertEqual(record["review"], "approved")
            self.assertIn("invoice-policy.md#amount-reconciliation", [p["citation"] for p in record["policy_evidence"]])


class InvoiceMcpTests(unittest.IsolatedAsyncioTestCase):
    async def test_discovery_is_allowlisted_and_tools_validate_input(self):
        app = server.streamable_http_app()

        @asynccontextmanager
        async def local_transport(url):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app)) as client:
                async with streamable_http_client(url, http_client=client) as streams:
                    yield streams

        with patch("backend.mcp_tools.streamable_http_client", local_transport), patch.dict("os.environ", {
            "INTELLIFLOW_MCP_URL": "http://127.0.0.1:9000/mcp",
            "INTELLIFLOW_MCP_TOOLS": "lookup_invoice_policy",
        }):
            async with server.session_manager.run():
                tools = await list_tools()
                self.assertEqual(set(tools), {"mcp_lookup_invoice_policy"})
                policy = await call_tool("mcp_lookup_invoice_policy", {"query": "reconcile subtotal plus GST"})
                self.assertIn("invoice-policy.md#amount-reconciliation", policy)
                with patch.dict("os.environ", {"INTELLIFLOW_MCP_TOOLS": "lookup_supplier"}):
                    self.assertEqual(set(await list_tools()), {"mcp_lookup_supplier"})
                    result = await call_tool("mcp_lookup_supplier", {"supplier_name": "Meridian Office Supplies"})
                    self.assertEqual(json.loads(result), {"found": True, "supplier_id": "DEMO-001"})
                    with self.assertRaises(HTTPException) as rejected:
                        await call_tool("mcp_lookup_supplier", {"supplier_name": ""})
                    self.assertEqual(rejected.exception.status_code, 502)
                    self.assertIn("returned an error", rejected.exception.detail)
