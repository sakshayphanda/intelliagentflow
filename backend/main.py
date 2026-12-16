from collections import defaultdict
from dataclasses import dataclass, field
from graphlib import CycleError, TopologicalSorter
from secrets import token_urlsafe
from threading import Lock
from time import monotonic
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException
from httpx import RequestError
from ollama import ResponseError
from pydantic import BaseModel, Field, StringConstraints

from backend.agents import AgentConfig, run_agent
from backend.chat import router as chat_router
from backend.document_text import MAX_WORKFLOW_INPUT
from backend.invoice_policy import search_policy
from backend.invoices import Invoice, InvoiceCheck, check_invoice, extract_local, extract_with_ai
from backend.mcp_tools import list_tools
from backend.pdf_documents import router as pdf_router

app = FastAPI(title="IntelliAgentFlow")
app.include_router(chat_router)
app.include_router(pdf_router)


class Step(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=1, max_length=80)
    value: str = Field(default="", max_length=10_000)


class InputStep(Step):
    kind: Literal["input"]
    value: str = Field(default="", max_length=MAX_WORKFLOW_INPUT)


class TransformStep(Step):
    kind: Literal["transform"]
    operation: Literal["trim", "uppercase", "lowercase"] = "trim"


class ConditionStep(Step):
    kind: Literal["condition"]
    value: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000)]


class OutputStep(Step):
    kind: Literal["output"]


class InvoiceExtractStep(Step):
    kind: Literal["invoice_extract"]
    extraction: Literal["local", "openai"] = "local"


class InvoiceCheckStep(Step):
    kind: Literal["invoice_check"]
    policy: Literal["off", "lexical", "hybrid"] = "off"


class ApprovalStep(Step):
    kind: Literal["approval"]


class AgentStep(Step):
    kind: Literal["agent"]
    agentId: str = Field(default="", max_length=100)


WorkflowStep = Annotated[
    InputStep | TransformStep | ConditionStep | OutputStep | InvoiceExtractStep | InvoiceCheckStep | ApprovalStep | AgentStep,
    Field(discriminator="kind"),
]
BRANCHING_STEPS = {"condition", "invoice_check"}


class Link(BaseModel):
    source: str
    target: str
    port: Literal["true", "false"] | None = None


class Workflow(BaseModel):
    nodes: list[WorkflowStep] = Field(min_length=2, max_length=100)
    edges: list[Link] = Field(min_length=1, max_length=200)
    agents: list[AgentConfig] = Field(default_factory=list, max_length=100)


StepValue = str | Invoice | InvoiceCheck


class StepResult(BaseModel):
    id: str
    label: str
    status: Literal["completed", "skipped", "waiting", "approved", "rejected"]
    value: StepValue | None = None
    branch: Literal["true", "false"] | None = None
    route_label: str | None = None


class RunResult(BaseModel):
    steps: list[StepResult]
    outputs: list[StepResult]
    approval_token: str | None = None


class ReviewDecision(BaseModel):
    decision: Literal["approve", "reject"]


@dataclass
class Execution:
    nodes: dict[str, WorkflowStep]
    incoming: dict[str, Link]
    order: list[str]
    agents: dict[str, AgentConfig]
    results: dict[str, StepResult] = field(default_factory=dict)
    position: int = 0

    def report(self, approval_token: str | None = None) -> RunResult:
        return RunResult(
            steps=list(self.results.values()),
            outputs=[
                result for node_id, result in self.results.items()
                if self.nodes[node_id].kind == "output" and result.status == "completed"
            ],
            approval_token=approval_token,
        )


# Local preview only. Each token resumes the original server-held execution once.
pending_reviews: dict[str, tuple[float, Execution]] = {}
pending_lock = Lock()


def pause(execution: Execution) -> RunResult:
    token = token_urlsafe(32)
    with pending_lock:
        now = monotonic()
        for expired in [key for key, (expiry, _) in pending_reviews.items() if expiry <= now]:
            del pending_reviews[expired]
        if len(pending_reviews) >= 32:
            raise HTTPException(503, "Too many runs are awaiting review. Resolve a pending review and retry.")
        pending_reviews[token] = (now + 1800, execution)
    return execution.report(approval_token=token)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/mcp/tools")
async def mcp_tools():
    return [{"name": tool["name"], "description": tool["description"]} for tool in (await list_tools()).values()]


@app.post("/api/run")
def run(workflow: Workflow) -> RunResult:
    execution = prepare_execution(workflow)
    return advance(execution)


def prepare_execution(workflow: Workflow) -> Execution:
    """Validate the graph and order each step after its input."""
    nodes = {node.id: node for node in workflow.nodes}
    validate_nodes(nodes, len(workflow.nodes))

    incoming: dict[str, Link] = {}
    outgoing: dict[str, set[str | None]] = defaultdict(set)
    graph = TopologicalSorter()
    for node_id in nodes:
        graph.add(node_id)

    for edge in workflow.edges:
        validate_link(edge, nodes, incoming)
        incoming[edge.target] = edge
        outgoing[edge.source].add(edge.port)
        graph.add(edge.target, edge.source)

    for node in nodes.values():
        validate_connections(node, node.id in incoming, outgoing[node.id])

    agents = validate_agents(workflow)

    try:
        return Execution(nodes, incoming, list(graph.static_order()), agents)
    except CycleError as error:
        raise HTTPException(422, "Remove circular connections before running.") from error


def validate_agents(workflow: Workflow) -> dict[str, AgentConfig]:
    agents = {agent.id: agent for agent in workflow.agents}
    if len(agents) != len(workflow.agents):
        raise HTTPException(422, "Agent IDs must be unique.")
    for node in workflow.nodes:
        if isinstance(node, AgentStep) and node.agentId not in agents:
            raise HTTPException(422, f"Select a saved agent for {node.label}.")
    return agents


def validate_nodes(nodes: dict[str, WorkflowStep], count: int) -> None:
    if len(nodes) != count:
        raise HTTPException(422, "Step IDs must be unique.")
    if sum(node.kind == "input" for node in nodes.values()) != 1:
        raise HTTPException(422, "Add exactly one Input step.")
    if not any(node.kind == "output" for node in nodes.values()):
        raise HTTPException(422, "Add at least one Output step.")


def validate_link(edge: Link, nodes: dict[str, WorkflowStep], incoming: dict[str, Link]) -> None:
    source, target = nodes.get(edge.source), nodes.get(edge.target)
    if source is None or target is None:
        raise HTTPException(422, "Every connection must link two existing steps.")
    if source.kind == "output" or target.kind == "input":
        raise HTTPException(422, "Connect away from Input and toward Output.")
    if (source.kind in BRANCHING_STEPS) != (edge.port is not None):
        raise HTTPException(422, "Use a labeled port for each branching step.")
    if edge.target in incoming:
        raise HTTPException(422, f"{target.label} accepts one incoming connection.")


def validate_connections(node: WorkflowStep, has_input: bool, ports: set[str | None]) -> None:
    if node.kind != "input" and not has_input:
        raise HTTPException(422, f"Connect an incoming step to {node.label}.")
    if node.kind in BRANCHING_STEPS and ports != {"true", "false"}:
        raise HTTPException(422, f"Connect both branches of {node.label}.")
    if node.kind != "output" and not ports:
        raise HTTPException(422, f"Connect an outgoing step to {node.label}.")


@app.post("/api/run/{token}/review")
def review(token: str, request: ReviewDecision) -> RunResult:
    with pending_lock:
        # Removing the token under the lock allows a single request to resume the run.
        pending = pending_reviews.pop(token, None)
    if pending is None or pending[0] <= monotonic():
        raise HTTPException(404, "This approval has expired or already been resolved.")

    _, execution = pending
    waiting_step_id = execution.order[execution.position]
    step = execution.results[waiting_step_id]
    approved = request.decision == "approve"
    step.status = "approved" if approved else "rejected"
    if isinstance(step.value, InvoiceCheck):
        step.value = step.value.model_copy(update={"review": step.status})
    execution.position += 1
    return advance(execution)


def advance(execution: Execution) -> RunResult:
    """Run from the current step until approval is needed or the workflow ends."""
    while execution.position < len(execution.order):
        node = execution.nodes[execution.order[execution.position]]
        result = execute_node(node, execution)
        execution.results[node.id] = result
        if result.status == "waiting":
            return pause(execution)
        execution.position += 1

    return execution.report()


def execute_node(node: WorkflowStep, execution: Execution) -> StepResult:
    link = execution.incoming.get(node.id)
    value: StepValue = node.value
    if link:
        upstream = execution.results[link.source]
        upstream_stopped = upstream.status in {"skipped", "rejected"}
        follows_other_branch = upstream.branch != link.port
        if upstream_stopped or follows_other_branch:
            return StepResult(id=node.id, label=node.label, status="skipped")
        value = upstream.value if upstream.value is not None else ""

    if isinstance(node, ApprovalStep):
        return StepResult(id=node.id, label=node.label, status="waiting", value=value)
    if isinstance(node, (ConditionStep, InvoiceCheckStep)):
        return execute_branch(node, value)
    if isinstance(node, AgentStep):
        text = value if isinstance(value, str) else value.model_dump_json()
        value = run_agent(execution.agents[node.agentId], text)
    else:
        value = process_value(node, value)
    return StepResult(id=node.id, label=node.label, status="completed", value=value)


def execute_branch(node: ConditionStep | InvoiceCheckStep, value: StepValue) -> StepResult:
    if isinstance(node, ConditionStep):
        matches = node.value.casefold() in require_text(node, value).casefold()
        branch, label = ("true", "Match") if matches else ("false", "Else")
    else:
        if not isinstance(value, Invoice):
            raise HTTPException(422, f"{node.label} expects a record from Extract invoice.")
        value = check_invoice(value)
        if node.policy != "off":
            query = " ".join(value.issues) if value.issues else "Export validated invoices as structured JSON"
            try:
                value.policy_evidence = search_policy(query, mode=node.policy)
            except (OSError, RequestError, ResponseError, ValueError) as error:
                raise HTTPException(503, "Invoice policy search is unavailable. Check Ollama and its embedding model.") from error
        branch, label = ("false", "Needs review") if value.issues else ("true", "Valid")

    return StepResult(
        id=node.id, label=node.label, status="completed", value=value, branch=branch, route_label=label
    )


def process_value(node: WorkflowStep, value: StepValue) -> StepValue:
    if isinstance(node, TransformStep):
        operations = {"trim": str.strip, "uppercase": str.upper, "lowercase": str.lower}
        return operations[node.operation](require_text(node, value))
    if isinstance(node, InvoiceExtractStep):
        text = require_text(node, value)
        if not text.strip():
            raise HTTPException(422, "Enter invoice text before running extraction.")
        # Existing saved workflows use "openai" to select AI extraction with either provider.
        if node.extraction == "openai":
            return extract_with_ai(text)
        return extract_local(text)
    if isinstance(node, OutputStep) and node.value and isinstance(value, str):
        return f"{node.value}: {value}"
    return value


def require_text(node: WorkflowStep, value: StepValue) -> str:
    if not isinstance(value, str):
        raise HTTPException(422, f"{node.label} expects text input.")
    return value
