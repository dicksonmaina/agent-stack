# Quickstart — jarvis-ai-hub-adoption

## Prerequisites

- Ollama running on `http://localhost:11434`
- Pull required models:
  - `ollama pull nomic-embed-text`
  - `ollama pull qwen3:latest`

## 1) Start Python in this directory

```bash
cd C:\Users\user\agent-stack\jarvis-ai-hub-adoption
python -i
```

## 2) Agentic RAG

```python
from rag_engine import JarvisRAG

rag = JarvisRAG()

# Index a folder
result = rag.index_folder("research", r"C:\Users\user\Documents\ObsidianVault", source_type="notes")
print(result)

# Ask a question
res = rag.ask("research", "What are the main poultry farm management topics?", k=6)
print(res.answer)
print("Sources:", res.sources)
```

## 3) Memory Engineering

```python
from memory_engineering import MemoryManager

mem = MemoryManager()

# Remember facts across 6 memory types
mem.remember("entity", "Richard", "Researcher; builds poultry farm systems")
mem.remember("workflow", "daily_build", "1. ingest docs 2. ask questions 3. summarize")
mem.append_conversation_turn("main", "user", "How do I improve RAG recall?")
mem.append_conversation_turn("main", "assistant", "Use hybrid search and chunk overlap tuning.")

# Recall later
print(mem.recall("entity", "Richard"))
print(mem.list_memories("conversational", limit=20))
```

## 4) Reasoning Router

```python
from reasoning_router import ReasoningRouter

router = ReasoningRouter()

# Pick strategy by name or alias
for strategy in ["Standard", "CoT", "ReAct", "Self-Reflection"]:
    result = router.run("Explain why hybrid search improves RAG recall", strategy=strategy)
    print(f"[{result.strategy}] {result.answer[:180]}...")
    print(f"  llm_calls={result.llm_calls}, latency_ms={result.latency_ms:.1f}")
```

## 5) List Available Strategies

```python
from reasoning_router import ReasoningRouter
router = ReasoningRouter()
for s in router.strategies():
    print(f"{s['name']} | {s['best_for']}")
```
