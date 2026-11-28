# jarvis-ai-hub-adoption

Portable, local-first artifacts ported from `oracle-devrel/oracle-ai-developer-hub` into the JARVIS/OpenClaw stack.

**What this is**
- Not an Oracle dependency. These are standalone Python modules that reuse your existing Hermes RAG, Ollama, SQLite, and memory graph.
- A practical adoption package: RAG engine, memory engineering layer, and reasoning router.

**What’s inside**
- `rag_engine.py` — multi-collection ChromaDB RAG with Ollama embeddings + synthesis
- `memory_engineering.py` — 6 memory types mapped to SQLite + filesystem summaries
- `reasoning_router.py` — 11 cognitive architectures selectable per task
- `QUICKSTART.md` — runnable demo commands
- `README.md` — this file

**How to use**
1. Ensure Ollama is running and `nomic-embed-text` is pulled.
2. Open a Python REPL in this directory.
3. Import `JarvisRAG`, `MemoryManager`, or `ReasoningRouter`.
4. See `QUICKSTART.md` for copy-paste demos.

**Source repo**
- https://github.com/oracle-devrel/oracle-ai-developer-hub
