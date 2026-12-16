import json
import os
from urllib.error import URLError
from urllib.request import Request, urlopen

from fastapi import HTTPException


def chat(messages: list[dict], **options) -> dict:
    base_url = os.environ.get("INTELLIFLOW_OLLAMA_URL", "http://localhost:11434").rstrip("/")
    payload = {
        "model": os.environ.get("INTELLIFLOW_OLLAMA_MODEL", "llama3.2"),
        "messages": messages,
        "stream": False,
        "options": {"num_predict": 2000},
        **options,
    }
    request = Request(
        f"{base_url}/api/chat",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            body = json.load(response)
        if not isinstance(body, dict) or body.get("done") is not True:
            raise ValueError("Incomplete Ollama response")
        message = body.get("message")
        if not isinstance(message, dict):
            raise ValueError("Incomplete Ollama response")
        return message
    except (URLError, TimeoutError, ValueError) as error:
        raise HTTPException(502, "Ollama request failed. Check the server and installed model.") from error
