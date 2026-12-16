import json
import os
from typing import Annotated, Literal
from urllib.error import URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from backend.invoices import extract_local
from backend.ollama import chat

ToolName = Literal["count_words", "extract_invoice_fields"]
TOOL_DESCRIPTIONS = {
    "count_words": "Count whitespace-separated words in the supplied text.",
    "extract_invoice_fields": "Read key fields from labeled invoice text.",
}
MAX_TOOL_CALLS = 3


class AgentConfig(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    description: str = Field(default="", max_length=300)
    model: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    prompt: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=6000)]
    tools: set[ToolName] = Field(default_factory=set, max_length=len(TOOL_DESCRIPTIONS))


class ToolArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(max_length=10_000)


def run_agent(agent: AgentConfig, text: str) -> str:
    if len(text) > 10_000:
        raise HTTPException(422, "Agent input must be at most 10,000 characters.")
    try:
        return run_ollama_agent(agent, text)
    except HTTPException as error:
        if not os.environ.get("OPENAI_API_KEY") or not (agent.model or os.environ.get("INTELLIFLOW_OPENAI_MODEL")):
            raise HTTPException(503, "Ollama failed and OpenAI fallback is not configured. Set OPENAI_API_KEY and INTELLIFLOW_OPENAI_MODEL (or an agent fallback model).") from error
    return run_openai_agent(agent, text)


def run_ollama_agent(agent: AgentConfig, text: str) -> str:
    messages = [{"role": "system", "content": agent.prompt}, {"role": "user", "content": text}]
    options = {}
    if agent.tools:
        options["tools"] = [
            {"type": "function", "function": {
                "name": name, "description": TOOL_DESCRIPTIONS[name],
                "parameters": ToolArguments.model_json_schema(),
            }} for name in sorted(agent.tools)
        ]
    for turn in range(MAX_TOOL_CALLS + 1):
        message = chat(messages, **options)
        calls = message.get("tool_calls", [])
        if not calls:
            content = message.get("content")
            if not isinstance(content, str) or not content.strip():
                raise HTTPException(502, "Ollama did not return text.")
            return content.strip()
        if not isinstance(calls, list) or turn == MAX_TOOL_CALLS or len(calls) != 1:
            raise HTTPException(502, "The agent exceeded its tool-call limit.")
        function = calls[0].get("function") if isinstance(calls[0], dict) else None
        if not isinstance(function, dict):
            raise HTTPException(502, "Ollama returned an invalid tool call.")
        result = tool_result(agent, {
            "name": function.get("name"), "call_id": str(turn),
            "arguments": json.dumps(function.get("arguments")),
        })
        messages.extend([message, {"role": "tool", "tool_name": function["name"], "content": result["output"]}])
    raise RuntimeError("Unreachable agent state")


def run_openai_agent(agent: AgentConfig, text: str) -> str:
    api_key = os.environ.get("OPENAI_API_KEY")
    model = agent.model or os.environ.get("INTELLIFLOW_OPENAI_MODEL")
    if not api_key or not model:
        raise HTTPException(503, "Set OPENAI_API_KEY and choose an agent model or set INTELLIFLOW_OPENAI_MODEL.")
    if len(text) > 10_000:
        raise HTTPException(422, "Agent input must be at most 10,000 characters.")

    history = [{"role": "user", "content": text}]
    for turn in range(MAX_TOOL_CALLS + 1):
        response = send_request(api_key, request_payload(agent, model, history))
        output = response.get("output", [])
        calls = [item for item in output if item.get("type") == "function_call"]
        if not calls:
            return response_text(output)
        if turn == MAX_TOOL_CALLS or len(calls) != 1:
            raise HTTPException(502, "The agent exceeded its tool-call limit.")
        history.extend(output)
        history.append(tool_result(agent, calls[0]))
    raise RuntimeError("Unreachable agent state")


def request_payload(agent: AgentConfig, model: str, history: list[dict]) -> dict:
    payload = {
        "model": model,
        "instructions": agent.prompt,
        "input": history,
        "store": False,
        "include": ["reasoning.encrypted_content"],
        "max_output_tokens": 2000,
    }
    if agent.tools:
        payload["tools"] = [
            {
                "type": "function", "name": name, "description": TOOL_DESCRIPTIONS[name], "strict": True,
                "parameters": ToolArguments.model_json_schema(),
            }
            for name in sorted(agent.tools)
        ]
        payload["parallel_tool_calls"] = False
    return payload


def send_request(api_key: str, payload: dict) -> dict:
    request = Request(
        "https://api.openai.com/v1/responses",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            body = json.load(response)
    except (URLError, TimeoutError, ValueError) as error:
        raise HTTPException(502, "The agent could not reach OpenAI or the request failed. Check the API key and model.") from error
    if body.get("status") != "completed":
        raise HTTPException(502, "The agent response was incomplete.")
    return body


def response_text(output: list[dict]) -> str:
    text = "\n".join(
        content.get("text", "")
        for item in output if item.get("type") == "message"
        for content in item.get("content", []) if content.get("type") == "output_text"
    ).strip()
    if not text:
        raise HTTPException(502, "The agent did not return text.")
    return text


def tool_result(agent: AgentConfig, call: dict) -> dict:
    name = call.get("name")
    if name not in agent.tools or not call.get("call_id"):
        raise HTTPException(502, "The agent requested a tool that is unavailable.")
    try:
        args = ToolArguments.model_validate_json(call["arguments"])
    except (KeyError, ValueError) as error:
        raise HTTPException(502, "The agent returned invalid tool arguments.") from error

    result = (
        json.dumps({"words": len(args.text.split())}) if name == "count_words"
        else extract_local(args.text).model_dump_json()
    )
    return {"type": "function_call_output", "call_id": call["call_id"], "output": result}
