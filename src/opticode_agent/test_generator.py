"""
Hidden test generator: uses Grok to generate assert-based tests from the task description.
These tests are run against each candidate to decide accuracy.
"""
import os
from typing import Optional

from openai import OpenAI

from .generator.candidate_generator import XAI_BASE_URL, GROK_MODEL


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


class HiddenTestGenerator:
    """Generates hidden test code from a task description using Grok."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.api_key = api_key or os.environ.get("XAI_API_KEY", "")
        self.base_url = base_url or XAI_BASE_URL
        self.model = model or os.environ.get("XAI_MODEL") or GROK_MODEL

    def _client(self) -> OpenAI:
        if not self.api_key:
            raise ValueError("XAI_API_KEY not set.")
        return OpenAI(api_key=self.api_key, base_url=self.base_url)

    def generate(self, task_description: str, language: str = "python") -> Optional[str]:
        """
        Generate hidden test code for the task. Returns Python code that uses
        assert statements only (no pytest). The candidate solution will be executed
        first, then this test code. Return None if generation fails.
        """
        if language != "python":
            return None
        prompt = f"""Generate 8 to 12 hidden test cases for this coding task. The solution code will be run first, then your test code.
Rules:
- Output ONLY valid Python code, no markdown and no explanation.
- Use plain assert statements only, e.g. assert func(1) == 2 or assert add(1,2) == 3.
- Do NOT use pytest or unittest. Do NOT use print.
- Cover edge cases and a few normal cases.
- Assume the solution defines the required function(s) or names that your asserts will call.

Task:
{task_description}
"""
        try:
            client = self._client()
            resp = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You output only Python code. No markdown fences, no explanation."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.2,
                max_tokens=1024,
            )
            content = (resp.choices[0].message.content or "").strip()
            return _extract_code(content) if content else None
        except Exception:
            return None
