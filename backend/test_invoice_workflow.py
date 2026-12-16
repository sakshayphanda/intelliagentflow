import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.main import app


VALID_TEXT = """Invoice number: INV-EVAL-001
Supplier: Example Office Supplies
Invoice date: 2026-11-24
Supplier GSTIN: 27ABCDE1234F1Z5
Currency: INR
Subtotal: 100.00
GST rate: 18%
GST amount: 18.00
Total: 118.00"""

EXPECTED_RECORD = {
    "invoice_number": "INV-EVAL-001",
    "supplier": "Example Office Supplies",
    "invoice_date": "2026-11-24",
    "supplier_gstin": "27ABCDE1234F1Z5",
    "currency": "INR",
    "subtotal": "100.00",
    "gst_rate": "18%",
    "gst_amount": "18.00",
    "total": "118.00",
}


class InvoiceWorkflowEvaluations(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("backend.main.pending_reviews", {}))
        self.client = self.enterContext(TestClient(app))

    def run_invoice(self, text):
        response = self.client.post("/api/run", json={
            "nodes": [
                {"id": "input", "kind": "input", "label": "Invoice document", "value": text},
                {"id": "extract", "kind": "invoice_extract", "label": "Extract invoice", "extraction": "local"},
                {"id": "check", "kind": "invoice_check", "label": "Validate invoice"},
                {"id": "valid", "kind": "output", "label": "Validated invoice"},
                {"id": "approve", "kind": "approval", "label": "Review invoice"},
                {"id": "reviewed", "kind": "output", "label": "Reviewed invoice"},
            ],
            "edges": [
                {"source": "input", "target": "extract"},
                {"source": "extract", "target": "check"},
                {"source": "check", "target": "valid", "port": "true"},
                {"source": "check", "target": "approve", "port": "false"},
                {"source": "approve", "target": "reviewed"},
            ],
        })
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def assert_needs_review(self, result, expected_record, issue):
        steps = {step["id"]: step for step in result["steps"]}
        self.assertEqual(steps["extract"]["value"], expected_record)
        self.assertEqual(steps["check"]["route_label"], "Needs review")
        self.assertIn(issue, steps["check"]["value"]["issues"])
        self.assertEqual(steps["approve"]["status"], "waiting")
        self.assertEqual(result["outputs"], [])
        self.assertTrue(result["approval_token"])

    def test_valid_invoice_passes_with_the_expected_fields(self):
        result = self.run_invoice(VALID_TEXT)
        self.assertIsNone(result["approval_token"])
        self.assertEqual([item["id"] for item in result["outputs"]], ["valid"])
        self.assertEqual(result["outputs"][0]["value"], {
            "invoice": EXPECTED_RECORD, "issues": [], "review": None,
        })

    def test_wrong_total_pauses_and_can_be_approved_once(self):
        result = self.run_invoice(VALID_TEXT.replace("Total: 118.00", "Total: 120.00"))
        self.assert_needs_review(result, {**EXPECTED_RECORD, "total": "120.00"},
                                 "The subtotal plus GST does not equal the invoice total.")

        review_path = f"/api/run/{result['approval_token']}/review"
        response = self.client.post(review_path, json={"decision": "approve"})
        self.assertEqual(response.status_code, 200, response.text)
        reviewed = response.json()
        self.assertIsNone(reviewed["approval_token"])
        self.assertEqual([item["id"] for item in reviewed["outputs"]], ["reviewed"])
        self.assertEqual(reviewed["outputs"][0]["value"]["review"], "approved")
        self.assertEqual(self.client.post(review_path, json={"decision": "approve"}).status_code, 404)

    def test_missing_invoice_number_stays_blank_and_rejection_stops_output(self):
        result = self.run_invoice(VALID_TEXT.split("\n", 1)[1])
        self.assert_needs_review(result, {**EXPECTED_RECORD, "invoice_number": None},
                                 "Invoice number is missing or ambiguous.")

        response = self.client.post(f"/api/run/{result['approval_token']}/review", json={"decision": "reject"})
        self.assertEqual(response.status_code, 200, response.text)
        rejected = response.json()
        self.assertIsNone(rejected["approval_token"])
        self.assertEqual(rejected["outputs"], [])
        self.assertEqual(next(step for step in rejected["steps"] if step["id"] == "reviewed")["status"], "skipped")

    def test_conflicting_totals_stay_blank_and_require_review(self):
        result = self.run_invoice(f"{VALID_TEXT}\nGrand total: 120.00")
        self.assert_needs_review(result, {**EXPECTED_RECORD, "total": None},
                                 "Total is missing or is not a valid nonnegative amount.")
