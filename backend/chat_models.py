"""Model clients shared by Chat and the agent graph."""

import os

from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI


def ollama_model() -> ChatOllama:
    return ChatOllama(
        model=os.environ.get("INTELLIFLOW_OLLAMA_MODEL", "llama3.2"),
        base_url=os.environ.get("INTELLIFLOW_OLLAMA_URL", "http://localhost:11434"),
        num_predict=2000,
        client_kwargs={"timeout": 30},
    )


def openai_model(model: str, api_key: str) -> ChatOpenAI:
    return ChatOpenAI(
        model=model,
        api_key=api_key,
        base_url="https://api.openai.com/v1",
        use_responses_api=True,
        output_version="responses/v1",
        store=False,
        include=["reasoning.encrypted_content"],
        max_tokens=2000,
        timeout=30,
        max_retries=0,
    )
