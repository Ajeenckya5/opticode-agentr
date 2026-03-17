"""
OptiCode-Agent orchestration: Task → Parser → Generator → Verifier → Predictor → Controller → Executor.
"""
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from .parser import TaskParser, TaskSpec
from .generator import CandidateGenerator, GenerationResult
from .verifier import VerifierStack, VerificationResult
from .predictor import MetaPredictor, CandidateAttributes
from .controller import MILPController, ControllerDecision, ControllerDecisionDetails
from .executor import Executor, ExecutionResult
from .test_generator import HiddenTestGenerator


@dataclass
class PipelineState:
    """Full pipeline state for visualization: candidates, verification, attributes, decision details."""

    task_description: str
    spec: TaskSpec
    candidates: List[GenerationResult] = field(default_factory=list)
    verification_results: List[VerificationResult] = field(default_factory=list)
    attributes: List[CandidateAttributes] = field(default_factory=list)
    decision_details: Optional[ControllerDecisionDetails] = None
    chosen_index: Optional[int] = None
    initial_index: Optional[int] = None  # first feasible or 0 for comparison
    chosen_code: Optional[str] = None
    execution_result: Optional[ExecutionResult] = None
    hidden_tests: Optional[str] = None  # generated hidden test code used for accuracy
    solver_output: Optional[str] = None  # Julia/solver-style bounds, variables, solution
    timings: Optional[Dict[str, float]] = None  # pipeline phase timings (seconds)

    @property
    def initial_attributes(self) -> Optional[CandidateAttributes]:
        if self.initial_index is not None and self.initial_index < len(self.attributes):
            return self.attributes[self.initial_index]
        return None

    @property
    def chosen_attributes(self) -> Optional[CandidateAttributes]:
        if self.chosen_index is not None and self.chosen_index < len(self.attributes):
            return self.attributes[self.chosen_index]
        return None


class OptiCodeAgent:
    """Six-module pipeline for budget-constrained LLM code generation and repair."""

    def __init__(
        self,
        max_candidates: int = 5,
        max_repair_rounds: int = 3,
        latency_budget_sec: Optional[float] = None,
        cost_budget_usd: Optional[float] = None,
        grok_api_key: Optional[str] = None,
    ):
        self.parser = TaskParser()
        self.generator = CandidateGenerator(api_key=grok_api_key)
        self.verifier = VerifierStack()
        self.test_generator = HiddenTestGenerator(api_key=grok_api_key)
        self.predictor = MetaPredictor()
        self.controller = MILPController(
            latency_max=latency_budget_sec,
            cost_max=cost_budget_usd,
        )
        self.executor = Executor(max_repair_rounds=max_repair_rounds)
        self.max_candidates = max_candidates

    def run(
        self,
        task_description: str,
        starter_code: Optional[str] = None,
        tests: Optional[str] = None,
    ) -> tuple[Optional[str], ExecutionResult]:
        """Parse → generate → verify → predict → decide → execute. Returns (code, execution_result)."""
        code, result, _ = self.run_with_state(task_description, starter_code=starter_code, tests=tests)
        return code, result

    def run_with_state(
        self,
        task_description: str,
        starter_code: Optional[str] = None,
        tests: Optional[str] = None,
    ) -> tuple[Optional[str], ExecutionResult, PipelineState]:
        """Same as run but returns full PipelineState for visualization."""
        spec = self.parser.parse(task_description, starter_code=starter_code, tests=tests)
        if spec.max_candidates is not None:
            n = min(self.max_candidates, spec.max_candidates)
        else:
            n = self.max_candidates

        state = PipelineState(task_description=task_description, spec=spec)
        timings: Dict[str, float] = {}
        t0_total = time.perf_counter()

        t0 = time.perf_counter()
        candidates: List[GenerationResult] = self.generator.generate(
            spec.description, starter_code=spec.starter_code, max_candidates=n
        )
        timings["generate_sec"] = time.perf_counter() - t0
        state.candidates = candidates
        if not candidates:
            timings["total_sec"] = time.perf_counter() - t0_total
            state.timings = timings
            state.execution_result = ExecutionResult(
                success=False, stdout="", stderr="No candidates generated", exit_code=1, duration_sec=0.0
            )
            return None, state.execution_result, state

        # Generate hidden tests from task if user did not provide tests (used for accuracy)
        t0 = time.perf_counter()
        test_code = spec.tests
        if not test_code:
            test_code = self.test_generator.generate(spec.description, spec.language)
        state.hidden_tests = test_code
        timings["hidden_tests_sec"] = time.perf_counter() - t0

        t0 = time.perf_counter()
        ver_results = [self.verifier.verify(c.code, spec.language, test_code) for c in candidates]
        timings["verify_sec"] = time.perf_counter() - t0
        state.verification_results = ver_results

        t0 = time.perf_counter()
        attrs = self.predictor.predict(candidates, ver_results)
        timings["predict_sec"] = time.perf_counter() - t0
        state.attributes = attrs

        t0 = time.perf_counter()
        decision_details = self.controller.decide_with_details(attrs)
        timings["controller_sec"] = time.perf_counter() - t0
        state.decision_details = decision_details
        timings["total_sec"] = time.perf_counter() - t0_total
        state.timings = timings
        state.solver_output = self.controller.format_solver_output(attrs, decision_details, timings)
        if decision_details is None:
            state.execution_result = ExecutionResult(
                success=False, stdout="", stderr="No feasible candidate", exit_code=1, duration_sec=0.0
            )
            return None, state.execution_result, state

        decision = decision_details.decision
        state.chosen_index = decision.selected_index
        # Initial = first feasible candidate (naive choice); if none feasible, 0
        feasible_idxs = [i for i, f in enumerate(decision_details.feasible) if f]
        state.initial_index = feasible_idxs[0] if feasible_idxs else 0

        chosen = candidates[decision.selected_index]
        state.chosen_code = chosen.code
        t0 = time.perf_counter()
        result = self.executor.run(chosen.code, spec.language)
        timings["execution_sec"] = time.perf_counter() - t0
        timings["total_sec"] = time.perf_counter() - t0_total
        state.timings = timings
        state.execution_result = result
        state.solver_output = self.controller.format_solver_output(attrs, decision_details, timings)
        return chosen.code, result, state
