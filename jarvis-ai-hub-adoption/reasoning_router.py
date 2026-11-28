"""
jarvis-ai-hub-adoption / reasoning_router.py
Reasoning strategy router for JARVIS/OpenClaw.

Ported from:
  - oracle-devrel/oracle-ai-developer-hub
    notebooks/agent_reasoning_demo.ipynb
    apps/agent-reasoning/

What changed:
  - agent-reasoning PyPI package  ->  local router using direct Ollama HTTP API
  - Rich TUI demos                ->  programmatic strategy dispatch
  - Notebook-only examples        ->  importable functions + OpenClaw-friendly facade
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from typing import Callable

import requests

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

DEFAULT_OLLAMA_BASE_URL = os.environ.get("JARVIS_OLLAMA_BASE_URL", "http://localhost:11434")
DEFAULT_REASONING_MODEL = os.environ.get("JARVIS_REASONING_MODEL", "qwen3:latest")


# ---------------------------------------------------------------------------
# Domain models
# ---------------------------------------------------------------------------

@dataclass
class ReasoningResult:
    strategy: str
    query: str
    answer: str
    steps: list[str] = field(default_factory=list)
    llm_calls: int = 0
    latency_ms: float = 0.0
    metadata: dict = field(default_factory=dict)


@dataclass
class StrategySpec:
    name: str
    aliases: list[str]
    llm_calls: str
    best_for: str
    fn: Callable[..., ReasoningResult]


# ---------------------------------------------------------------------------
# Ollama helper
# ---------------------------------------------------------------------------

class OllamaClient:
    """Thin wrapper around Ollama /api/generate."""

    def __init__(self, base_url: str = DEFAULT_OLLAMA_BASE_URL, model: str = DEFAULT_REASONING_MODEL) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model

    def generate(self, prompt: str, *, max_tokens: int = 1024, temperature: float = 0.2, system: str | None = None) -> str:
        payload: dict = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"num_predict": max_tokens, "temperature": temperature},
        }
        if system:
            payload["system"] = system
        resp = requests.post(f"{self.base_url}/api/generate", json=payload, timeout=180)
        resp.raise_for_status()
        return resp.json().get("response", "").strip()


# ---------------------------------------------------------------------------
# Strategy implementations
# ---------------------------------------------------------------------------

def _make_client() -> OllamaClient:
    return OllamaClient()


def strategy_standard(query: str, *, _client: OllamaClient | None = None) -> ReasoningResult:
    client = _client or _make_client()
    t0 = time.perf_counter()
    answer = client.generate(query)
    dt = (time.perf_counter() - t0) * 1000
    return ReasoningResult(
        strategy="Standard",
        query=query,
        answer=answer,
        steps=[query],
        llm_calls=1,
        latency_ms=dt,
    )


def strategy_cot(query: str, *, _client: OllamaClient | None = None) -> ReasoningResult:
    client = _client or _make_client()
    prompt = (
        "Solve this step-by-step. Show your reasoning clearly, then give a concise final answer.\n\n"
        f"Question: {query}\n\nReasoning:\n"
    )
    t0 = time.perf_counter()
    raw = client.generate(prompt, max_tokens=1200)
    dt = (time.perf_counter() - t0) * 1000
    steps = [line.strip() for line in raw.splitlines() if line.strip()]
    return ReasoningResult(
        strategy="Chain of Thought",
        query=query,
        answer=raw,
        steps=steps,
        llm_calls=1,
        latency_ms=dt,
    )


def strategy_self_consistency(query: str, *, _client: OllamaClient | None = None) -> ReasoningResult:
    client = _client or _make_client()
    t0 = time.perf_counter()
    paths = []
    for _ in range(3):
        paths.append(client.generate(f"Answer this concisely.\n\n{query}"))
    dt = (time.perf_counter() - t0) * 1000
    # simple majority-like synthesis: ask model to pick/integrate
    synth_prompt = (
        "Here are multiple candidate answers to the same question.\n"
        "Integrate them into one high-confidence answer.\n\n"
        + "\n".join(f"- {p}" for p in paths)
        + f"\n\nQuestion: {query}\n\nIntegrated answer:\n"
    )
    answer = client.generate(synth_prompt, max_tokens=800)
    return ReasoningResult(
        strategy="Self-Consistency",
        query=query,
        answer=answer,
        steps=paths + [answer],
        llm_calls=4,
        latency_ms=dt,
        metadata={"paths": paths},
    )


def strategy_react(query: str, *, _client: OllamaClient | None = None) -> ReasoningResult:
    client = _client or _make_client()
    prompt = (
        "Use the following tool outputs as observation context if provided.\n"
        "Format strictly as:\n"
        "Thought: ...\nAction: search | calculate | none\nObservation: ...\nThought: ...\nFinal Answer: ...\n\n"
        f"Question: {query}\n\nBegin:\n"
    )
    t0 = time.perf_counter()
    raw = client.generate(prompt, max_tokens=1000)
    dt = (time.perf_counter() - t0) * 1000
    return ReasoningResult(
        strategy="ReAct",
        query=query,
        answer=raw,
        steps=[raw],
        llm_calls=1,
        latency_ms=dt,
    )


def strategy_decomposed(query: str, *, _client: OllamaClient | None = None) -> ReasoningResult:
    client = _client or _make_client()
    plan_prompt = (
        "Break this task into numbered sub-tasks only, no extra prose.\n\n"
        f"Task: {query}\n\n1."
    )
    t0 = time.perf_counter()
    plan = "1. " + client.generate(plan_prompt, max_tokens=500)
    steps = [line.strip() for line in plan.splitlines() if line.strip()]

    solve_prompt = (
        "Given these sub-tasks, solve them in order and synthesize a final answer.\n\n"
        f"Sub-tasks:\n{plan}\n\nFinal answer:\n"
    )
    answer = client.generate(solve_prompt, max_tokens=1000)
    dt = (time.perf_counter() - t0) * 1000
    return ReasoningResult(
        strategy="Decomposed Prompting",
        query=query,
        answer=answer,
        steps=steps + [answer],
        llm_calls=2,
        latency_ms=dt,
    )


def strategy_least_to_most(query: str, *, _client: OllamaClient | None = None) -> ReasoningResult:
    client = _client or _make_client()
    subq_prompt = (
        "Rewrite this as 3-5 easier sub-questions, ordered from easiest to hardest, one per line.\n\n"
        f"Question: {query}\n\n1."
    )
    t0 = time.perf_counter()
    subqs_raw = "1. " + client.generate(subq_prompt, max_tokens=400)
    subqs = [line.strip() for line in subqs_raw.splitlines() if line.strip()]

    answers = []
    for subq in subqs:
        answers.append(client.generate(f"Answer briefly.\n\n{subq}", max_tokens=300))

    final_prompt = (
        "Use the sub-answers below to answer the original question.\n\n"
        + "\n".join(f"- {q}\n  {a}" for q, a in zip(subqs, answers))
        + f"\n\nOriginal question: {query}\n\nFinal answer:\n"
    )
    answer = client.generate(final_prompt, max_tokens=800)
    dt = (time.perf_counter() - t0) * 1000
    return ReasoningResult(
        strategy="Least-to-Most",
        query=query,
        answer=answer,
        steps=subqs + answers + [answer],
        llm_calls=1 + len(subqs) + 1,
        latency_ms=dt,
    )


def strategy_self_reflection(query: str, *, _client: OllamaClient | None = None) -> ReasoningResult:
    client = _client or _client if False else _make_client()
    t0 = time.perf_counter()
    draft = client.generate(f"Draft the best answer you can.\n\n{query}", max_tokens=800)
    critique = client.generate(
        "Critique this answer strictly. List issues and an improved version.\n\n"
        f"Draft:\n{draft}\n\nCritique and improved answer:\n",
        max_tokens=900,
    )
    final = client.generate(
        "Return only the final polished answer, no critique.\n\n"
        f"Improved version:\n{critique}\n\nFinal polished answer:\n",
        max_tokens=800,
    )
    dt = (time.perf_counter() - t0) * 1000
    return ReasoningResult(
        strategy="Self-Reflection",
        query=query,
        answer=final,
        steps=[draft, critique, final],
        llm_calls=3,
        latency_ms=dt,
    )


def strategy_refinement_loop(query: str, *, _client: OllamaClient | None = None) -> ReasoningResult:
    client = _client or _make_client()
    t0 = time.perf_counter()
    text = client.generate(f"Answer:\n\n{query}", max_tokens=800)
    steps = [text]
    for i in range(3):
        feedback = client.generate(
            "Score this answer 0-1 and rewrite it improved. Format: SCORE: <float>\nImproved:\n"
            f"Answer:\n{text}\n\nFeedback and improved version:\n",
            max_tokens=900,
        )
        score_match = re.search(r"SCORE:\s*([0-9.]+)", feedback, flags=re.IGNORECASE)
        score = float(score_match.group(1)) if score_match else 0.0
        improved = feedback.split("Improved:", 1)[-1].strip() if "Improved:" in feedback else feedback
        steps.append(improved)
        text = improved
        if score >= 0.9:
            break
    dt = (time.perf_counter() - t0) * 1000
    return ReasoningResult(
        strategy="Refinement Loop",
        query=query,
        answer=text,
        steps=steps,
        llm_calls=1 + len(steps) - 1,
        latency_ms=dt,
    )


def strategy_tot(query: str, *, _client: OllamaClient | None = None) -> ReasoningResult:
    client = _client or _make_client()
    t0 = time.perf_counter()
    candidates = [client.generate(f"Propose one distinct approach/solution.\n\n{query}") for _ in range(3)]
    score_prompt = (
        "Score each candidate 0-1 for likely correctness, then pick the best."
        " Return as JSON array: [{\"score\": float, \"reason\": \"...\"}]\n\n"
        + "\n".join(f"Candidate {i+1}:\n{c}\n" for i, c in enumerate(candidates))
    )
    raw_scores = client.generate(score_prompt, max_tokens=600)
    try:
        scores = json.loads(re.search(r"\[.*\]", raw_scores, flags=re.DOTALL).group(0))
    except Exception:
        scores = [{"score": 0.5, "reason": "parse-fallback"}] * len(candidates)
    best_idx = max(range(len(scores)), key=lambda i: scores[i].get("score", 0))
    best = candidates[best_idx]
    dt = (time.perf_counter() - t0) * 1000
    return ReasoningResult(
        strategy="Tree of Thoughts",
        query=query,
        answer=best,
        steps=candidates + [raw_scores, best],
        llm_calls=1 + len(candidates) + 1,
        latency_ms=dt,
        metadata={"scores": scores},
    )


def strategy_recursive_lm(query: str, *, _client: OllamaClient | None = None) -> ReasoningResult:
    client = _client or _make_client()
    t0 = time.perf_counter()
    prompt = (
        "If helpful, emit pseudo-calls like SUBQUERY: ... up to 3 times, then answer.\n\n"
        f"Question: {query}\n\nAnswer:\n"
    )
    raw = client.generate(prompt, max_tokens=1000)
    dt = (time.perf_counter() - t0) * 1000
    return ReasoningResult(
        strategy="Recursive LM",
        query=query,
        answer=raw,
        steps=[raw],
        llm_calls=1,
        latency_ms=dt,
    )


def strategy_complex_pipeline(query: str, *, _client: OllamaClient | None = None) -> ReasoningResult:
    client = _client or _make_client()
    t0 = time.perf_counter()

    def stage(prompt: str) -> str:
        return client.generate(prompt, max_tokens=1000)

    s1 = stage(
        "Improve technical accuracy without changing meaning.\n\n"
        f"Source:\n{stage(f'Draft an answer:\n\n{query}')}\n\nPolished:\n"
    )
    s2 = stage(
        "Improve structure and clarity.\n\n"
        f"Source:\n{s1}\n\nImproved:\n"
    )
    s3 = stage(
        "Add concise examples or analogies where useful.\n\n"
        f"Source:\n{s2}\n\nFinal:\n"
    )
    dt = (time.perf_counter() - t0) * 1000
    return ReasoningResult(
        strategy="Complex Refinement Pipeline",
        query=query,
        answer=s3,
        steps=[s1, s2, s3],
        llm_calls=4,
        latency_ms=dt,
    )


# ---------------------------------------------------------------------------
# Registry + router
# ---------------------------------------------------------------------------

STRATEGIES: list[StrategySpec] = [
    StrategySpec("Standard", ["standard"], "1", "Simple Q&A, summaries, translations", strategy_standard),
    StrategySpec("Chain of Thought", ["cot", "chain_of_thought"], "1", "Math, logic, analysis, debugging", strategy_cot),
    StrategySpec("Tree of Thoughts", ["tot", "tree_of_thoughts"], "O(width x depth)", "Complex puzzles, creative problem-solving", strategy_tot),
    StrategySpec("ReAct", ["react"], "up to 5", "Fact-checking, calculations, research queries", strategy_react),
    StrategySpec("Self-Reflection", ["reflection", "self_reflection"], "2-10", "Creative writing, code generation, high-accuracy tasks", strategy_self_reflection),
    StrategySpec("Self-Consistency", ["consistency", "self_consistency"], "k=5", "Math problems, objective questions, definite answers", strategy_self_consistency),
    StrategySpec("Decomposed Prompting", ["decomposed"], "n+2", "Planning, multi-part questions, research synthesis", strategy_decomposed),
    StrategySpec("Least-to-Most", ["least_to_most", "ltm"], "n+1", "Education, multi-step reasoning, progressive explanations", strategy_least_to_most),
    StrategySpec("Recursive LM", ["recursive", "rlm"], "up to 8", "Data processing, long-context tasks, programmatic reasoning", strategy_recursive_lm),
    StrategySpec("Refinement Loop", ["refinement", "refinement_loop"], "up to 20", "Technical writing, documentation, polished content", strategy_refinement_loop),
    StrategySpec("Complex Refinement Pipeline", ["complex_refinement", "pipeline"], "up to 30", "Production content, reports, articles, high-stakes docs", strategy_complex_pipeline),
]


def find_strategy(name_or_alias: str) -> StrategySpec | None:
    key = name_or_alias.strip().lower().replace(" ", "_")
    for spec in STRATEGIES:
        if key == spec.name.lower().replace(" ", "_"):
            return spec
        if key in [a.lower() for a in spec.aliases]:
            return spec
    return None


# ---------------------------------------------------------------------------
# Facade
# ---------------------------------------------------------------------------

class ReasoningRouter:
    """Select and run reasoning strategies by name."""

    def __init__(self, base_url: str = DEFAULT_OLLAMA_BASE_URL, model: str = DEFAULT_REASONING_MODEL) -> None:
        self.base_url = base_url
        self.model = model
        self._client = OllamaClient(base_url=base_url, model=model)

    def run(self, query: str, strategy: str = "Standard") -> ReasoningResult:
        spec = find_strategy(strategy)
        if spec is None:
            raise ValueError(f"Unknown reasoning strategy: {strategy}")
        return spec.fn(query, _client=self._client)

    def strategies(self) -> list[dict]:
        return [
            {
                "name": s.name,
                "aliases": s.aliases,
                "llm_calls": s.llm_calls,
                "best_for": s.best_for,
            }
            for s in STRATEGIES
        ]
