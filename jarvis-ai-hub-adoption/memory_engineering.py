"""
jarvis-ai-hub-adoption / memory_engineering.py
Memory engineering layer for JARVIS/OpenClaw.

Ported from:
  - oracle-devrel/oracle-ai-developer-hub
    notebooks/memory_context_engineering_agents.ipynb
    notebooks/oracle_agent_memory_long_conversations.ipynb
    guides/memory_engineering_*

What changed:
  - Oracle AI Database 26ai vector tables  ->  SQLite + ChromaDB + memory graph + filesystem
  - 6 Oracle-specific memory tables         ->  6 local-backed memory abstractions
  - OracleTextSplitter / OracleEmbeddings   ->  RecursiveCharacterTextSplitter + OllamaEmbeddings
  - LangChain Oracle memory                 ->  OpenClaw-native memory graph + SQLite + file summaries
"""

from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Sequence

# Optional: reuse RAG engine if available
try:
    from rag_engine import make_embeddings  # type: ignore
except Exception:
    def make_embeddings(model: str = "nomic-embed-text"):  # type: ignore
        from langchain_ollama import OllamaEmbeddings
        return OllamaEmbeddings(model=model)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DEFAULT_DB_PATH = Path(
    "C:/Users/user/agent-stack/jarvis-ai-hub-adoption/memory.db"
)
DEFAULT_SUMMARY_DIR = Path(
    "C:/Users/user/agent-stack/jarvis-ai-hub-adoption/memory-summaries"
)
DEFAULT_EMBEDDING_MODEL = "nomic-embed-text"


# ---------------------------------------------------------------------------
# Domain models
# ---------------------------------------------------------------------------

@dataclass
class MemoryRecord:
    memory_type: str  # conversational | knowledge | workflow | toolbox | entity | summary
    key: str
    value: str
    metadata: dict = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    updated_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=2)


# ---------------------------------------------------------------------------
# SQLite-backed memory core
# ---------------------------------------------------------------------------

class SQLiteMemoryStore:
    """Persistent memory store using SQLite."""

    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                memory_type TEXT NOT NULL,
                key TEXT NOT NULL,
                value TEXT NOT NULL,
                metadata TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_mem_type ON memories(memory_type);
            CREATE INDEX IF NOT EXISTS idx_mem_key ON memories(key);

            CREATE TABLE IF NOT EXISTS tool_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tool_name TEXT NOT NULL,
                input TEXT NOT NULL,
                output TEXT NOT NULL,
                latency_ms REAL,
                created_at TEXT NOT NULL
            );
            """
        )
        self.conn.commit()

    def upsert(self, record: MemoryRecord) -> int:
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        row = self.conn.execute(
            """
            SELECT id FROM memories
            WHERE memory_type = ? AND key = ?
            """,
            (record.memory_type, record.key),
        ).fetchone()

        meta_json = json.dumps(record.metadata, ensure_ascii=False, sort_keys=True)
        if row:
            self.conn.execute(
                """
                UPDATE memories
                SET value = ?, metadata = ?, updated_at = ?
                WHERE id = ?
                """,
                (record.value, meta_json, now, row["id"]),
            )
            memory_id = row["id"]
        else:
            cursor = self.conn.execute(
                """
                INSERT INTO memories(memory_type, key, value, metadata, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (record.memory_type, record.key, record.value, meta_json, now, now),
            )
            memory_id = cursor.lastrowid

        self.conn.commit()
        return memory_id

    def get(self, memory_type: str, key: str) -> MemoryRecord | None:
        row = self.conn.execute(
            """
            SELECT * FROM memories WHERE memory_type = ? AND key = ?
            """,
            (memory_type, key),
        ).fetchone()
        if not row:
            return None
        return MemoryRecord(
            memory_type=row["memory_type"],
            key=row["key"],
            value=row["value"],
            metadata=json.loads(row["metadata"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def list_by_type(self, memory_type: str, limit: int = 200) -> list[MemoryRecord]:
        rows = self.conn.execute(
            """
            SELECT * FROM memories WHERE memory_type = ?
            ORDER BY updated_at DESC
            LIMIT ?
            """,
            (memory_type, limit),
        ).fetchall()
        return [
            MemoryRecord(
                memory_type=r["memory_type"],
                key=r["key"],
                value=r["value"],
                metadata=json.loads(r["metadata"]),
                created_at=r["created_at"],
                updated_at=r["updated_at"],
            )
            for r in rows
        ]

    def log_tool(self, tool_name: str, input_payload: str, output: str, latency_ms: float) -> None:
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        self.conn.execute(
            """
            INSERT INTO tool_logs(tool_name, input, output, latency_ms, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (tool_name, input_payload, output, latency_ms, now),
        )
        self.conn.commit()

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass


# ---------------------------------------------------------------------------
# File-system summary memory
# ---------------------------------------------------------------------------

class SummaryMemoryStore:
    """Compact long-context summaries written to markdown files."""

    def __init__(self, directory: Path | str = DEFAULT_SUMMARY_DIR) -> None:
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def write_summary(self, session_id: str, summary_text: str) -> Path:
        path = self.directory / f"{session_id}.md"
        path.write_text(summary_text, encoding="utf-8")
        return path

    def read_summary(self, session_id: str) -> str | None:
        path = self.directory / f"{session_id}.md"
        if not path.exists():
            return None
        return path.read_text(encoding="utf-8")

    def list_summaries(self) -> list[str]:
        return sorted(p.stem for p in self.directory.glob("*.md"))


# ---------------------------------------------------------------------------
# Memory manager facade
# ---------------------------------------------------------------------------

class MemoryManager:
    """
    Unified memory interface exposing the 6 memory types from the Oracle notebook,
    mapped to local backends:

      - conversational : SQLite key/value per thread
      - knowledge      : Chroma-backed documents + SQLite metadata
      - workflow       : SQLite patterns + learned actions
      - toolbox        : SQLite tool definitions
      - entity         : memory graph + optional embeddings
      - summary        : markdown summaries for long conversations
    """

    def __init__(
        self,
        db_path: Path | str = DEFAULT_DB_PATH,
        summary_dir: Path | str = DEFAULT_SUMMARY_DIR,
        embedding_model: str = DEFAULT_EMBEDDING_MODEL,
    ) -> None:
        self.store = SQLiteMemoryStore(db_path)
        self.summaries = SummaryMemoryStore(summary_dir)
        self.embedding_model = embedding_model
        self._embeddings = None

    @property
    def embeddings(self):
        if self._embeddings is None:
            self._embeddings = make_embeddings(self.embedding_model)
        return self._embeddings

    # ------------------------------------------------------------------
    # Generic CRUD used by all memory types
    # ------------------------------------------------------------------

    def remember(self, memory_type: str, key: str, value: str, metadata: dict | None = None) -> MemoryRecord:
        record = MemoryRecord(
            memory_type=memory_type,
            key=key,
            value=value,
            metadata=metadata or {},
        )
        self.store.upsert(record)
        return record

    def recall(self, memory_type: str, key: str) -> MemoryRecord | None:
        return self.store.get(memory_type, key)

    def list_memories(self, memory_type: str, limit: int = 200) -> list[MemoryRecord]:
        return self.store.list_by_type(memory_type, limit=limit)

    # ------------------------------------------------------------------
    # Specialized helpers
    # ------------------------------------------------------------------

    def append_conversation_turn(self, thread_id: str, role: str, content: str) -> None:
        key = f"thread:{thread_id}:history"
        prev = self.store.get("conversational", key)
        history = prev.value if prev else ""
        entry = f"\n[{role}] {content}\n"
        self.remember("conversational", key, history + entry, metadata={"thread_id": thread_id})

    def save_entity(self, name: str, facts: str, entity_type: str = "entity") -> MemoryRecord:
        return self.remember(
            "entity",
            name,
            facts,
            metadata={"entity_type": entity_type},
        )

    def save_tool_log(self, tool_name: str, input_payload: str, output: str, latency_ms: float) -> None:
        self.store.log_tool(tool_name, input_payload, output, latency_ms)

    def write_session_summary(self, session_id: str, summary: str) -> Path:
        return self.summaries.write_summary(session_id, summary)

    def read_session_summary(self, session_id: str) -> str | None:
        return self.summaries.read_summary(session_id)

    def close(self) -> None:
        self.store.close()
