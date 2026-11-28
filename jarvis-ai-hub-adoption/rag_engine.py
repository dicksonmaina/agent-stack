"""
jarvis-ai-hub-adoption / rag_engine.py
Portable agentic RAG engine for JARVIS/OpenClaw.

Ported from: oracle-devrel/oracle-ai-developer-hub
  - notebooks/agentic_rag_langchain_oracledb_demo.ipynb
  - notebooks/hybrid_retrieval_pipeline.ipynb

What changed:
  - OracleVS / OracleEmbeddings / OracleTextSplitter  ->  ChromaDB + OllamaEmbeddings
  - Oracle AI Database 26ai                           ->  SQLite / local filesystem
  - langchain-oracledb                                ->  langchain_chroma / langchain_ollama
  - OCI-specific configs                              ->  local-only config

Runtime dependencies:
  - Ollama server running on http://localhost:11434
  - ChromaDB available via langchain_chroma
  - Optional: hermes RAG server on port 9000
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Sequence

from langchain_ollama import OllamaEmbeddings
from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.embeddings import Embeddings

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DEFAULT_PERSIST_DIR = Path(
    os.environ.get("JARVIS_RAG_PERSIST_DIR", "C:/Users/user/agent-stack/jarvis-ai-hub-adoption/chroma")
)
DEFAULT_EMBEDDING_MODEL = os.environ.get("JARVIS_RAG_EMBEDDING_MODEL", "nomic-embed-text")
DEFAULT_CHAT_MODEL = os.environ.get("JARVIS_RAG_CHAT_MODEL", "qwen3:latest")
DEFAULT_CHUNK_SIZE = 1024
DEFAULT_CHUNK_OVERLAP = 128


# ---------------------------------------------------------------------------
# Domain models
# ---------------------------------------------------------------------------

@dataclass
class CollectionMeta:
    name: str
    source_type: str  # pdf | web | repo | general | notes
    file_hash: str = ""
    doc_count: int = 0
    created_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=2)


@dataclass
class RetrievalResult:
    collection: str
    query: str
    answer: str
    sources: list[str] = field(default_factory=list)
    scores: list[float] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Embedding factory
# ---------------------------------------------------------------------------

def make_embeddings(model: str = DEFAULT_EMBEDDING_MODEL) -> Embeddings:
    return OllamaEmbeddings(model=model)


# ---------------------------------------------------------------------------
# Text processing
# ---------------------------------------------------------------------------

def _sanitize_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_").lower() or "default"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def split_text(
    text: str,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[str]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    return splitter.split_text(text)


# ---------------------------------------------------------------------------
# Collection management
# ---------------------------------------------------------------------------

class MultiCollectionStore:
    """Thin wrapper around Chroma that manages multiple named collections."""

    def __init__(
        self,
        persist_dir: Path | str = DEFAULT_PERSIST_DIR,
        embedding_model: str = DEFAULT_EMBEDDING_MODEL,
    ) -> None:
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.embeddings = make_embeddings(embedding_model)
        self._collections: dict[str, Chroma] = {}
        self._meta: dict[str, CollectionMeta] = {}
        self._load_meta()

    # ------------------------------------------------------------------
    # metadata persistence
    # ------------------------------------------------------------------

    def _meta_path(self) -> Path:
        return self.persist_dir / "collections.json"

    def _load_meta(self) -> None:
        p = self._meta_path()
        if not p.exists():
            return
        data = json.loads(p.read_text(encoding="utf-8"))
        for name, obj in data.items():
            self._meta[name] = CollectionMeta(**obj)

    def _save_meta(self) -> None:
        data = {name: asdict(meta) for name, meta in self._meta.items()}
        self._meta_path().write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    # ------------------------------------------------------------------
    # collection access
    # ------------------------------------------------------------------

    def get_collection(self, name: str) -> Chroma:
        if name not in self._collections:
            self._collections[name] = Chroma(
                collection_name=_sanitize_filename(name),
                persist_directory=str(self.persist_dir),
                embedding_function=self.embeddings,
            )
        return self._collections[name]

    def list_collections(self) -> list[CollectionMeta]:
        return list(self._meta.values())

    # ------------------------------------------------------------------
    # ingestion
    # ------------------------------------------------------------------

    def ingest_text(
        self,
        collection: str,
        text: str,
        metadata: dict | None = None,
        source_type: str = "general",
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    ) -> int:
        """Chunk text and add to named collection. Returns doc count added."""
        chunks = split_text(text, chunk_size=chunk_overlap, chunk_overlap=chunk_overlap)
        if not chunks:
            return 0

        docs = []
        for i, chunk in enumerate(chunks):
            docs.append(
                Document(
                    page_content=chunk,
                    metadata={
                        "collection": collection,
                        "chunk_index": i,
                        "source_type": source_type,
                        **(metadata or {}),
                    },
                )
            )

        store = self.get_collection(collection)
        store.add_documents(docs)

        # update meta
        meta = self._meta.setdefault(
            collection,
            CollectionMeta(name=collection, source_type=source_type),
        )
        meta.doc_count += len(docs)
        meta.source_type = source_type
        self._save_meta()
        return len(docs)

    def ingest_file(
        self,
        collection: str,
        path: Path | str,
        source_type: str | None = None,
    ) -> int:
        """Ingest a single text file into a collection."""
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(path)

        text = path.read_text(encoding="utf-8", errors="replace")
        source_type = source_type or _guess_source_type(path)
        return self.ingest_text(
            collection,
            text,
            metadata={"source_path": str(path), "file_name": path.name},
            source_type=source_type,
        )

    def ingest_folder(
        self,
        collection: str,
        folder: Path | str,
        pattern: str = "**/*.{txt,md,json,csv,py,js,ts,yaml,yml}",
        source_type: str = "notes",
    ) -> dict[str, int]:
        """Ingest all matching files from a folder. Returns {file: count}."""
        folder = Path(folder)
        results: dict[str, int] = {}
        for path in folder.glob(pattern):
            if path.is_file():
                try:
                    n = self.ingest_file(collection, path, source_type=source_type)
                    results[str(path)] = n
                except Exception as exc:
                    results[str(path)] = f"ERROR: {exc}"
        return results

    # ------------------------------------------------------------------
    # retrieval
    # ------------------------------------------------------------------

    def similarity_search(
        self,
        collection: str,
        query: str,
        k: int = 6,
        filter_source_type: str | None = None,
    ) -> list[Document]:
        store = self.get_collection(collection)
        kwargs: dict = {"k": k}
        if filter_source_type:
            kwargs["filter"] = {"source_type": filter_source_type}
        return store.similarity_search(query, **kwargs)

    def retrieve(
        self,
        collection: str,
        query: str,
        k: int = 6,
        filter_source_type: str | None = None,
    ) -> RetrievalResult:
        docs = self.similarity_search(collection, query, k=k, filter_source_type=filter_source_type)
        return RetrievalResult(
            collection=collection,
            query=query,
            answer=_join_docs(docs),
            sources=[d.metadata.get("source_path", d.metadata.get("file_name", "")) for d in docs],
            scores=[],
        )

    # ------------------------------------------------------------------
    # deletion
    # ------------------------------------------------------------------

    def delete_collection(self, name: str) -> None:
        store = self.get_collection(name)
        store.delete(store.get()["ids"])
        self._meta.pop(name, None)
        self._save_meta()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _join_docs(docs: Sequence[Document], max_chars: int = 8000) -> str:
    parts = []
    total = 0
    for i, d in enumerate(docs, 1):
        header = f"[{i}] source={d.metadata.get('source_path') or d.metadata.get('file_name', '?')}"
        body = d.page_content.strip()
        text = f"{header}\n{body}\n"
        if total + len(text) > max_chars:
            break
        parts.append(text)
        total += len(text)
    return "\n".join(parts)


def _guess_source_type(path: Path) -> str:
    suffix = path.suffix.lower()
    mapping = {
        ".pdf": "pdf",
        ".md": "notes",
        ".txt": "notes",
        ".csv": "general",
        ".json": "general",
        ".py": "repo",
        ".js": "repo",
        ".ts": "repo",
        ".yaml": "general",
        ".yml": "general",
    }
    return mapping.get(suffix, "general")


# ---------------------------------------------------------------------------
# Minimal LLM answer synthesis (uses Ollama directly)
# ---------------------------------------------------------------------------

class OllamaSynthesizer:
    """Very small Ollama-backed synthesizer. Replace with OpenClaw turn if preferred."""

    def __init__(self, model: str = DEFAULT_CHAT_MODEL, base_url: str = "http://localhost:11434") -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")

    def ask(self, context: str, question: str, max_tokens: int = 512) -> str:
        try:
            import requests  # type: ignore

            prompt = (
                "You are a precise research assistant. Use ONLY the context below to answer.\n"
                "If the answer is not in the context, say so explicitly.\n\n"
                f"CONTEXT:\n{context[:12000]}\n\nQUESTION: {question}\n\nANSWER:"
            )
            resp = requests.post(
                f"{self.base_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": prompt,
                    "stream": False,
                    "options": {"num_predict": max_tokens, "temperature": 0.2},
                },
                timeout=120,
            )
            resp.raise_for_status()
            return resp.json().get("response", "").strip()
        except Exception as exc:
            return f"[synthesis error: {exc}]"


# ---------------------------------------------------------------------------
# Convenience facade
# ---------------------------------------------------------------------------

class JarvisRAG:
    """Top-level facade used by MCP skills / OpenClaw turns."""

    def __init__(self, persist_dir: Path | str = DEFAULT_PERSIST_DIR) -> None:
        self.store = MultiCollectionStore(persist_dir)
        self.synthesizer = OllamaSynthesizer()

    def index_folder(self, collection: str, folder: Path | str, source_type: str = "notes") -> dict:
        return self.store.ingest_folder(collection, folder, source_type=source_type)

    def ask(self, collection: str, question: str, k: int = 6, synthesize: bool = True) -> RetrievalResult:
        result = self.store.retrieve(collection, question, k=k)
        if synthesize:
            result.answer = self.synthesizer.ask(result.answer, question)
        return result

    def collections(self) -> list[CollectionMeta]:
        return self.store.list_collections()
