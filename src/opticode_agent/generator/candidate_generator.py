"""
Module B: Candidate Generator
Multi-LLM, multi-prompt candidate code generation. Uses xAI Grok API.
"""
import os
import time
from dataclasses import dataclass
from typing import List, Optional

from openai import OpenAI


@dataclass
class GenerationResult:
    """One candidate code solution from a model/prompt pair."""

    code: str
    model_id: str
    prompt_strategy: str
    latency_sec: float = 0.0
    cost_usd: float = 0.0
    raw_response: Optional[str] = None


# Default Grok model; xAI uses OpenAI-compatible API (see https://docs.x.ai/docs/models)
XAI_BASE_URL = "https://api.x.ai/v1"
GROK_MODEL = "grok-code-fast-1"  # code-focused; valid: grok-3-mini, grok-3, grok-4-0709


def _build_messages(prompt_strategy: str, task_description: str, starter_code: Optional[str]) -> list:
    """Build system + user messages for the chosen prompt strategy."""
    system = (
        "You are an expert programmer. Reply with only the requested code, no markdown fences or explanation."
    )
    if prompt_strategy == "direct":
        user = task_description
        if starter_code:
            user = f"{task_description}\n\nStarter code to complete or extend:\n```python\n{starter_code}\n```"
    else:
        user = (
            f"Step by step, then provide the final code.\nTask: {task_description}"
            + (f"\nStarter code:\n```python\n{starter_code}\n```" if starter_code else "")
        )
    return [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]


def _extract_code(raw: str) -> str:
    """Extract Python code from model output (strip markdown if present)."""
    raw = raw.strip()
    if "```python" in raw:
        start = raw.index("```python") + len("```python")
        end = raw.find("```", start)
        if end == -1:
            end = len(raw)
        return raw[start:end].strip()
    if "```" in raw:
        start = raw.index("```") + 3
        end = raw.find("```", start)
        if end == -1:
            end = len(raw)
        return raw[start:end].strip()
    return raw


class CandidateGenerator:
    """Generates candidate code using xAI Grok API and multiple prompt strategies."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        prompt_strategies: Optional[List[str]] = None,
    ):
        self.api_key = api_key or os.environ.get("XAI_API_KEY", "")
        self.base_url = base_url or XAI_BASE_URL
        self.model = model or os.environ.get("XAI_MODEL") or GROK_MODEL
        self.prompt_strategies = prompt_strategies or ["direct", "step-by-step"]

    def _client(self) -> OpenAI:
        if not self.api_key:
            raise ValueError("XAI_API_KEY not set. Set the environment variable or pass api_key.")
        return OpenAI(api_key=self.api_key, base_url=self.base_url)

    def generate(
        self,
        task_description: str,
        starter_code: Optional[str] = None,
        max_candidates: int = 5,
    ) -> List[GenerationResult]:
        """Generate up to max_candidates code solutions using Grok."""
        results: List[GenerationResult] = []
        seen = set()
        client = self._client()
        for strategy in self.prompt_strategies:
            if len(results) >= max_candidates:
                break
            messages = _build_messages(strategy, task_description, starter_code)
            t0 = time.perf_counter()
            try:
                resp = client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=0.3,
                    max_tokens=2048,
                )
                latency = time.perf_counter() - t0
                content = (resp.choices[0].message.content or "").strip()
                code = _extract_code(content)
                # Rough cost: use usage if available else heuristic
                usage = getattr(resp, "usage", None)
                cost = 0.0
                if usage and getattr(usage, "total_tokens", None):
                    cost = (usage.total_tokens / 1_000_000) * 2.0  # approximate $/1M
                key = (strategy, code[:200])
                if key not in seen:
                    seen.add(key)
                    results.append(
                        GenerationResult(
                            code=code,
                            model_id=self.model,
                            prompt_strategy=strategy,
                            latency_sec=latency,
                            cost_usd=cost,
                            raw_response=content[:500],
                        )
                    )
            except Exception as e:
                # Skip this strategy on error but continue
                results.append(
                    GenerationResult(
                        code=f"# Error: {e}",
                        model_id=self.model,
                        prompt_strategy=strategy,
                        latency_sec=time.perf_counter() - t0,
                        cost_usd=0.0,
                        raw_response=str(e)[:200],
                    )
                )
        # If we need more candidates, repeat strategies with different temperature
        idx = 0
        while len(results) < max_candidates and idx < len(self.prompt_strategies):
            strategy = self.prompt_strategies[idx]
            messages = _build_messages(strategy, task_description, starter_code)
            t0 = time.perf_counter()
            try:
                resp = client.chat.completions.create(
                    model=self.model,
                    messages=messages,
                    temperature=0.7 + (len(results) * 0.1),
                    max_tokens=2048,
                )
                latency = time.perf_counter() - t0
                content = (resp.choices[0].message.content or "").strip()
                code = _extract_code(content)
                usage = getattr(resp, "usage", None)
                cost = (getattr(usage, "total_tokens", 0) or 0) / 1_000_000 * 2.0
                key = (strategy, code[:200])
                if key not in seen:
                    seen.add(key)
                    results.append(
                        GenerationResult(
                            code=code,
                            model_id=self.model,
                            prompt_strategy=strategy,
                            latency_sec=latency,
                            cost_usd=cost,
                            raw_response=content[:500],
                        )
                    )
            except Exception:
                pass
            idx += 1
        return results
