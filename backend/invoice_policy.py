import math
import os
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Literal

from langchain_core.documents import Document
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import OllamaEmbeddings
from pydantic import BaseModel


SOURCE = "invoice-policy.md"
STOP_WORDS = set("a an and are as at be before by can could do for from how i in is it its may me of on or our should the their this to us we what when where which who why will with you your invoice invoices".split())


class PolicyPassage(BaseModel):
    citation: str
    text: str


@lru_cache(maxsize=1)
def passages() -> tuple[PolicyPassage, ...]:
    text = (Path(__file__).with_name("demo_docs") / "invoice" / SOURCE).read_text(encoding="utf-8")
    sections = re.split(r"^## ", text, flags=re.MULTILINE)[1:]
    return tuple(PolicyPassage(citation=f"{SOURCE}#{section}", text=body.strip())
                 for section, body in (item.split("\n", 1) for item in sections))


def terms(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.casefold())) - STOP_WORDS


def lexical_rank(query: str) -> list[PolicyPassage]:
    corpus = [(passage, terms(passage.text)) for passage in passages()]
    frequencies = Counter(word for _, words in corpus for word in words)
    query_terms = terms(query)
    scored = [(sum(math.log1p(len(corpus) / frequencies[word]) for word in sorted(query_terms & words)), passage)
              for passage, words in corpus]
    return [passage for score, passage in sorted(scored, key=lambda row: (-row[0], row[1].citation)) if score]


@lru_cache(maxsize=2)
def vector_index(base_url: str, model: str) -> InMemoryVectorStore:
    embeddings = OllamaEmbeddings(model=model, base_url=base_url, client_kwargs={"timeout": 15})
    documents = [Document(page_content=p.text, metadata={"citation": p.citation}) for p in passages()]
    return InMemoryVectorStore.from_documents(documents, embeddings)


def search_policy(query: str, *, mode: Literal["lexical", "vector", "hybrid"] = "lexical",
                  limit: int = 2) -> list[PolicyPassage]:
    if mode == "lexical":
        return lexical_rank(query)[:limit]

    url = os.environ.get("INTELLIFLOW_OLLAMA_URL", "http://localhost:11434")
    model = os.environ.get("INTELLIFLOW_EMBEDDING_MODEL", "all-minilm")
    vector = vector_index(url, model).similarity_search(query, k=len(passages()))
    ranked = [PolicyPassage(citation=item.metadata["citation"], text=item.page_content) for item in vector]
    if mode == "vector":
        return ranked[:limit]

    # Reciprocal rank fusion combines ranks without comparing incompatible scores.
    scores: dict[str, float] = defaultdict(float)
    for ranking in (ranked, lexical_rank(query)):
        for rank, item in enumerate(ranking, 1):
            scores[item.citation] += 1 / (60 + rank)
    return sorted(ranked, key=lambda item: (-scores[item.citation], item.citation))[:limit]
