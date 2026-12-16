# Northstar demo accounts payable policy

## invoice-identity

Record the supplier name and invoice number exactly as printed. Send missing or conflicting identifiers to human review before exporting an invoice.

## date-currency

Use an unambiguous invoice date in YYYY-MM-DD and a three-letter currency code. Ask the reviewer to confirm an ambiguous date or currency.

## supplier-gstin

For invoices charging GST, record the supplier GSTIN and check its format. When a GSTIN is missing or malformed, ask the reviewer to confirm it against the source invoice.

## amount-reconciliation

Reconcile subtotal plus GST against the printed total. Compare the listed GST rate with the tax amount. Route missing amounts or discrepancies to review. Preserve the printed amounts in the exported record.

## exception-review

A reviewer approves or rejects invoices flagged by validation. Approval permits export with the issues attached. Rejection stops export. A policy lookup cannot approve an invoice.

## invoice-export

Export validated invoices as structured JSON. Include the recorded supplier, invoice number, date, currency, and printed amounts.
