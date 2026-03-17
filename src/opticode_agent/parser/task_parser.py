"""
Module A: Task Parser
Natural language + optional starter code/tests/budgets → structured TaskSpec.
"""
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class TaskSpec:
    """Structured representation of a programming task."""

    description: str
    starter_code: Optional[str] = None
    tests: Optional[str] = None
    language: str = "python"
    # Optional resource budgets (from user or defaults)
    latency_budget_sec: Optional[float] = None
    cost_budget_usd: Optional[float] = None
    max_candidates: Optional[int] = None
    max_repair_rounds: Optional[int] = None


class TaskParser:
    """Parses a natural-language coding task into TaskSpec."""

    def parse(
        self,
        task_description: str,
        starter_code: Optional[str] = None,
        tests: Optional[str] = None,
        language: str = "python",
        latency_budget_sec: Optional[float] = None,
        cost_budget_usd: Optional[float] = None,
        max_candidates: Optional[int] = None,
        max_repair_rounds: Optional[int] = None,
    ) -> TaskSpec:
        return TaskSpec(
            description=task_description.strip(),
            starter_code=starter_code,
            tests=tests,
            language=language,
            latency_budget_sec=latency_budget_sec,
            cost_budget_usd=cost_budget_usd,
            max_candidates=max_candidates,
            max_repair_rounds=max_repair_rounds,
        )
