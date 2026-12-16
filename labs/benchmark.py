import argparse
import json
import math
import os
from dataclasses import dataclass
from time import perf_counter

from fastapi import HTTPException
from pydantic import ValidationError

from backend.invoice_policy import search_policy
from backend.invoices import Invoice, check_invoice, extract_local, extract_with_ollama, extract_with_openai_usage, number
from labs.invoice_data import Case, cases


@dataclass(frozen=True)
class Prediction:
    expected: Invoice
    actual: Invoice | None
    seconds: float


def normalize(field: str, value: str | None):
    if value is None:
        return None
    if field in {"subtotal", "gst_amount", "total", "gst_rate"}:
        amount = number(value.removesuffix("%").strip() if field == "gst_rate" else value)
        return amount if amount is not None else value
    return value


def p95(values: list[float]) -> float:
    return round(sorted(values)[math.ceil(len(values) * 0.95) - 1] * 1000, 2)


def invoice_metrics(rows: list[Prediction]) -> dict:
    fields = list(Invoice.model_fields)
    correct = dict.fromkeys(fields, 0)
    complete = review = unsafe = schema_valid = risky = 0
    for row in rows:
        expected_review = bool(check_invoice(row.expected).issues)
        match = {
            field: row.actual is not None
            and normalize(field, getattr(row.actual, field)) == normalize(field, getattr(row.expected, field))
            for field in fields
        }
        schema_valid += row.actual is not None
        complete += all(match.values())
        actual_review = row.actual is not None and bool(check_invoice(row.actual).issues)
        review += actual_review
        risky += expected_review or not all(match.values())
        if row.actual is not None and not actual_review:
            unsafe += expected_review or not all(match.values())
        for field in fields:
            correct[field] += match[field]

    count = len(rows)
    return {
        "examples": count,
        "valid_schema": schema_valid / count,
        "field_accuracy": sum(correct.values()) / (len(fields) * count),
        "accuracy_by_field": {field: matches / count for field, matches in correct.items()},
        "exact_invoice_accuracy": complete / count,
        "routed_to_review": review / count,
        "unsafe_auto_exports": unsafe,
        "unsafe_share_of_risky_inputs": unsafe / risky if risky else None,
        "p95_ms": p95([row.seconds for row in rows]),
    }


def evaluate_invoices(extractor, examples: list[Case]) -> dict:
    predictions = []
    errors = []
    for example in examples:
        start = perf_counter()
        try:
            actual = extractor(example.text)
        except (HTTPException, ValidationError) as error:
            actual = None
            errors.append({"case": example.id, "reason": error.detail if isinstance(error, HTTPException) else "Invalid invoice schema"})
        predictions.append(Prediction(example.expected, actual, perf_counter() - start))
    return {**invoice_metrics(predictions), "errors": errors}


def evaluate_openai(examples: list[Case], rates: list[float] | None) -> dict:
    usage = []

    def extract(text):
        invoice, tokens = extract_with_openai_usage(text)
        if "input_tokens" in tokens and "output_tokens" in tokens:
            usage.append(tokens)
        return invoice

    report = evaluate_invoices(extract, examples)
    inputs = sum(item["input_tokens"] for item in usage)
    outputs = sum(item["output_tokens"] for item in usage)
    report["usage"] = {"measured_cases": len(usage), "input_tokens": inputs, "output_tokens": outputs}
    if rates is not None and usage:
        report["estimated_usd_per_measured_invoice"] = (inputs * rates[0] + outputs * rates[1]) / (1_000_000 * len(usage))
    return report


POLICY_QUERIES = {
    "invoice-identity": ["Supplier name and invoice number", "Where do I find conflicting identifiers?", "Record the invoice number exactly as printed"],
    "date-currency": ["What do I do with an ambiguous date?", "What currency code format is required?", "Is YYYY-MM-DD required?"],
    "supplier-gstin": ["Supplier GSTIN malformed", "How do we handle missing tax registration GSTIN?", "Check a GSTIN format"],
    "amount-reconciliation": ["Subtotal plus GST differs from the total", "How do I reconcile printed amounts?", "GST rate and tax amount discrepancy"],
    "exception-review": ["Does rejection stop export?", "Can a policy lookup approve an invoice?", "Reviewer approval for flagged invoices"],
    "invoice-export": ["Export validated invoice as structured JSON", "Which fields are included in JSON?", "Structured JSON for a validated record"],
    None: ["Who owns the building?", "How many holiday days do staff receive?", "Where is parking?", "What is our recycling schedule?", "Tell me the Wi-Fi password", "What is the exchange rate for Bitcoin?"],
}


def evaluate_retrieval(mode: str, limit: int) -> dict:
    reciprocal_ranks, latencies = [], []
    abstentions = unsupported = 0
    for reference, queries in POLICY_QUERIES.items():
        for query in queries:
            start = perf_counter()
            results = search_policy(query, mode=mode, limit=limit)
            latencies.append(perf_counter() - start)
            if reference is None:
                unsupported += 1
                abstentions += not results
                continue
            rank = next((index for index, item in enumerate(results, 1) if item.citation.endswith(f"#{reference}")), 0)
            reciprocal_ranks.append(1 / rank if rank else 0)
    return {
        "embedding_model": os.environ.get("INTELLIFLOW_EMBEDDING_MODEL", "all-minilm") if mode != "lexical" else None,
        "k": limit,
        "answerable_queries": len(reciprocal_ranks),
        "unsupported_queries": unsupported,
        "recall_at_k": sum(rank > 0 for rank in reciprocal_ranks) / len(reciprocal_ranks),
        "mrr_at_k": sum(reciprocal_ranks) / len(reciprocal_ranks),
        "retrieval_abstention": abstentions / unsupported,
        "p95_ms_including_first_query": p95(latencies),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate synthetic invoice extraction or cited policy search.")
    commands = parser.add_subparsers(dest="task", required=True)
    extraction = commands.add_parser("invoice")
    extraction.add_argument("--methods", nargs="+", default=["local"], choices=["local", "ollama", "openai"])
    extraction.add_argument("--limit", type=int, help="Evaluate just the first N cases for a smoke test.")
    extraction.add_argument("--openai-rates", nargs=2, type=float, metavar=("INPUT", "OUTPUT"),
                            help="USD per million tokens at the supplied input and output rates.")
    retrieval = commands.add_parser("retrieval")
    retrieval.add_argument("--methods", nargs="+", default=["lexical"], choices=["lexical", "vector", "hybrid"])
    retrieval.add_argument("-k", type=int, choices=range(1, 7), default=2)
    args = parser.parse_args()
    if args.task == "invoice":
        if args.limit is not None and args.limit < 1:
            parser.error("--limit must be positive.")
        if args.openai_rates and any(not math.isfinite(rate) or rate < 0 for rate in args.openai_rates):
            parser.error("--openai-rates must be finite and nonnegative.")
        methods = {"local": extract_local, "ollama": extract_with_ollama}
        if "openai" in args.methods and not all(os.environ.get(key) for key in ("OPENAI_API_KEY", "INTELLIFLOW_OPENAI_MODEL")):
            parser.error("Set OPENAI_API_KEY and INTELLIFLOW_OPENAI_MODEL to benchmark OpenAI.")
        examples = cases("test")[:args.limit]
        reports = {}
        for method in args.methods:
            if method == "openai":
                reports[method] = {"model": os.environ["INTELLIFLOW_OPENAI_MODEL"],
                                   **evaluate_openai(examples, args.openai_rates)}
            else:
                reports[method] = evaluate_invoices(methods[method], examples)
                if method == "ollama":
                    reports[method]["model"] = os.environ.get("INTELLIFLOW_OLLAMA_MODEL", "llama3.2")
    else:
        reports = {method: evaluate_retrieval(method, args.k) for method in args.methods}
    print(json.dumps(reports, indent=2))


if __name__ == "__main__":
    main()
