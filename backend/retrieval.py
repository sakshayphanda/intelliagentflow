import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import HTTPException
from httpx import RequestError
from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import OllamaEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from ollama import ResponseError
from pydantic import BaseModel, ConfigDict, StringConstraints

from backend.pdf_documents import PdfPage


class SearchArguments(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2_000)]


@lru_cache(maxsize=2)
def demo_index(base_url: str, model: str) -> InMemoryVectorStore:
    sources = Path(__file__).with_name("demo_docs")
    documents = [
        Document(page_content=path.read_text(encoding="utf-8"), metadata={"source": path.name})
        for path in sorted(sources.glob("*.md"))
    ]
    return build_index(documents, base_url, model, chunk_size=320, overlap=40)


def build_index(documents: list[Document], base_url: str, model: str, *, chunk_size: int, overlap: int) -> InMemoryVectorStore:
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=overlap)
    embeddings = OllamaEmbeddings(model=model, base_url=base_url, client_kwargs={"timeout": 15})
    return InMemoryVectorStore.from_documents(splitter.split_documents(documents), embeddings)


def pdf_passages(pages: list[PdfPage], query: str) -> list[PdfPage]:
    documents = [Document(page_content=page.text, metadata={"page": page.page}) for page in pages]
    url = os.environ.get("INTELLIFLOW_OLLAMA_URL", "http://localhost:11434")
    model = os.environ.get("INTELLIFLOW_EMBEDDING_MODEL", "all-minilm")
    try:
        index = build_index(documents, url, model, chunk_size=800, overlap=100)
        hits = index.similarity_search(query, k=3)
    except (OSError, RequestError, ResponseError, ValueError) as error:
        raise HTTPException(503, "PDF search is unavailable. Check Ollama and its embedding model.") from error
    return [PdfPage(page=hit.metadata["page"], text=hit.page_content) for hit in hits]


def search_demo_docs(query: str) -> str:
    url = os.environ.get("INTELLIFLOW_OLLAMA_URL", "http://localhost:11434")
    model = os.environ.get("INTELLIFLOW_EMBEDDING_MODEL", "all-minilm")
    try:
        hits = demo_index(url, model).similarity_search(query, k=2)
    except (OSError, RequestError, ResponseError, ValueError) as error:
        raise HTTPException(503, "Demo document search is unavailable. Check Ollama and pull the configured embedding model.") from error
    return json.dumps([{"source": hit.metadata["source"], "text": hit.page_content} for hit in hits])
