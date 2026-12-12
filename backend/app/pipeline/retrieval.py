"""RAG retrieval over our own kb_chunks table (SRS 4.2 step 4, 7.5).

LangChain notes:
- `Embeddings` is LangChain's interface for "text -> vector". We implement it
  on top of fastembed (a small ONNX runtime, no PyTorch), so any LangChain
  component that expects Embeddings could use it.
- `BaseRetriever` is the interface for "query -> list[Document]". Writing our
  own lets us keep the SRS table (kb_chunks) and filter by domain in SQL,
  instead of the tables langchain-postgres would create.
"""

import asyncio
from typing import Any

from langchain_core.callbacks import AsyncCallbackManagerForRetrieverRun, CallbackManagerForRetrieverRun
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.retrievers import BaseRetriever


class FastEmbedEmbeddings(Embeddings):
    """BAAI/bge-small-en-v1.5 (384 dims), downloaded once and run locally on CPU."""

    def __init__(self, model_name: str, cache_dir: str | None = None):
        self.model_name = model_name
        self.cache_dir = cache_dir
        self._model = None

    def _load(self):
        if self._model is None:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(self.model_name, cache_dir=self.cache_dir)
        return self._model

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        # passage_embed: the form used when *storing* chunks (the seed script uses this)
        return [v.tolist() for v in self._load().passage_embed(texts)]

    def embed_query(self, text: str) -> list[float]:
        # query_embed: bge models add a "search query" prefix for better matching
        return next(iter(self._load().query_embed(text))).tolist()

    async def aembed_query(self, text: str) -> list[float]:
        # The model is CPU-bound, so run it in a thread and keep the event loop free.
        return await asyncio.to_thread(self.embed_query, text)


class KBRetriever(BaseRetriever):
    """Top-k chunks for a query, optionally limited to one domain."""

    repo: Any
    embeddings: Embeddings
    domain: str | None = None
    k: int = 3
    max_distance: float = 0.35  # cosine distance: lower = more similar

    def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun) -> list[Document]:
        raise NotImplementedError("Use the async API: await retriever.ainvoke(query)")

    async def _aget_relevant_documents(
        self, query: str, *, run_manager: AsyncCallbackManagerForRetrieverRun
    ) -> list[Document]:
        vector = await self.embeddings.aembed_query(query)
        rows = await self.repo.kb_search(vector, self.domain, self.k)
        return [
            Document(
                page_content=r["content"],
                metadata={"source_title": r["source_title"], "domain": r["domain"], "distance": float(r["distance"])},
            )
            for r in rows
            if float(r["distance"]) <= self.max_distance
        ]
