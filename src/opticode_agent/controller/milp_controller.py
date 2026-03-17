"""
Module E: MILP Controller (approximation of MINLP)
Normalize attributes, filter feasible, select argmax Φ_ti; optional Pyomo.
"""
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from ..predictor.meta_predictor import CandidateAttributes


@dataclass
class ControllerDecision:
    """Selected candidate index and optional repair/escalation flags."""

    selected_index: int
    do_repair: bool = False
    do_escalate: bool = False


@dataclass
class ControllerDecisionDetails:
    """Decision plus per-candidate data for visualization."""

    decision: ControllerDecision
    utilities: List[float] = field(default_factory=list)
    feasible: List[bool] = field(default_factory=list)
    normalized: List[Tuple[float, float, float, float, float, float]] = field(default_factory=list)


# Default objective weights (α, β, γ, δ, η, μ)
DEFAULT_WEIGHTS = (0.45, 0.20, 0.15, 0.10, 0.05, 0.05)


class MILPController:
    """Select best feasible candidate by utility Φ = αÃ − βL̃ − γC̃ − δQ̃ − ηŨ − μX̃."""

    def __init__(
        self,
        alpha: float = 0.45,
        beta: float = 0.20,
        gamma: float = 0.15,
        delta: float = 0.10,
        eta: float = 0.05,
        mu: float = 0.05,
        latency_max: Optional[float] = None,
        cost_max: Optional[float] = None,
        accuracy_min: Optional[float] = None,
    ):
        self.alpha, self.beta, self.gamma = alpha, beta, gamma
        self.delta, self.eta, self.mu = delta, eta, mu
        self.latency_max = latency_max
        self.cost_max = cost_max
        self.accuracy_min = accuracy_min

    def decide(
        self,
        attributes: List[CandidateAttributes],
    ) -> Optional[ControllerDecision]:
        """Normalize, filter by budgets/quality, return argmax utility."""
        details = self.decide_with_details(attributes)
        return details.decision if details else None

    def decide_with_details(
        self,
        attributes: List[CandidateAttributes],
    ) -> Optional[ControllerDecisionDetails]:
        """Same as decide but returns utilities, feasibility, and normalized values for visualization."""
        if not attributes:
            return None
        norms = self._normalize(attributes)
        utilities = [self._utility(n) for n in norms]
        feasible = [self._feasible(attributes[i], norms[i]) for i in range(len(attributes))]
        feasible_pairs = [(i, norms[i]) for i in range(len(attributes)) if feasible[i]]
        if not feasible_pairs:
            decision = ControllerDecision(selected_index=0, do_repair=True)
        else:
            best_i = max(feasible_pairs, key=lambda x: self._utility(x[1]))[0]
            attr = attributes[best_i]
            decision = ControllerDecision(
                selected_index=best_i,
                do_repair=attr.accuracy < (self.accuracy_min or 0.7) and attr.repair_gain > 0.1,
                do_escalate=False,
            )
        return ControllerDecisionDetails(
            decision=decision,
            utilities=utilities,
            feasible=feasible,
            normalized=norms,
        )

    def _normalize(self, attrs: List[CandidateAttributes]) -> List[tuple]:
        def norm(a: CandidateAttributes) -> tuple:
            # (Ã, L̃, C̃, Q̃, Ũ, X̃) in [0,1]; for L,C,Q,U,X higher = worse (penalty)
            return (
                a.accuracy,
                min(1.0, a.latency / 60.0),
                min(1.0, a.cost * 100),
                min(1.0, a.compute / 10.0),
                a.uncertainty,
                a.complexity,
            )
        return [norm(a) for a in attrs]

    def _feasible(self, a: CandidateAttributes, n: tuple) -> bool:
        if self.latency_max is not None and a.latency > self.latency_max:
            return False
        if self.cost_max is not None and a.cost > self.cost_max:
            return False
        if self.accuracy_min is not None and a.accuracy < self.accuracy_min:
            return False
        if not a.syntax_valid:
            return False
        return True

    def _feasibility_reasons(self, a: CandidateAttributes) -> List[str]:
        """Exact reason(s) why a candidate is infeasible (which bound failed)."""
        reasons = []
        if self.latency_max is not None and a.latency > self.latency_max:
            reasons.append(f"latency {a.latency} > latency_max {self.latency_max}")
        if self.cost_max is not None and a.cost > self.cost_max:
            reasons.append(f"cost {a.cost} > cost_max {self.cost_max}")
        if self.accuracy_min is not None and a.accuracy < self.accuracy_min:
            reasons.append(f"accuracy {a.accuracy} < accuracy_min {self.accuracy_min}")
        if not a.syntax_valid:
            reasons.append("syntax_valid = False")
        return reasons

    def _utility(self, n: tuple) -> float:
        # Φ = αÃ − βL̃ − γC̃ − δQ̃ − ηŨ − μX̃
        a, l, c, q, u, x = n
        return self.alpha * a - self.beta * l - self.gamma * c - self.delta * q - self.eta * u - self.mu * x

    def format_solver_output(
        self,
        attributes: List[CandidateAttributes],
        details: Optional[ControllerDecisionDetails],
        timings: Optional[dict] = None,
    ) -> str:
        """Exact solver-style output: full-precision values, explicit bounds, all branches, time taken."""
        def exact(x: float) -> str:
            return repr(x) if x == x else "nan"  # exact value

        lines = [
            "========== MILP Controller — exact solver output ==========",
            "",
            "--- 1. Bounds (constraint bounds) ---",
            f"  latency_max   = {self.latency_max if self.latency_max is not None else 'None (no bound)'}",
            f"  cost_max      = {self.cost_max if self.cost_max is not None else 'None (no bound)'}",
            f"  accuracy_min  = {self.accuracy_min if self.accuracy_min is not None else 'None (no bound)'}",
            "  syntax_valid  = True (required)",
            "",
            "--- 2. Variable bounds (raw variables) ---",
            "  A (accuracy)   in [0, 1]",
            "  L (latency_s)  in [0, +inf);  constraint: L <= latency_max if set",
            "  C (cost_usd)   in [0, +inf);  constraint: C <= cost_max if set",
            "  Q (compute)    in [0, +inf);  Q = latency_sec * 0.1",
            "  U (uncertainty) in [0, 1]",
            "  X (complexity) in [0, 1]",
            "",
            "--- 3. Objective weights (exact) ---",
            f"  α = {exact(self.alpha)}   (accuracy)",
            f"  β = {exact(self.beta)}   (latency)",
            f"  γ = {exact(self.gamma)}   (cost)",
            f"  δ = {exact(self.delta)}   (compute)",
            f"  η = {exact(self.eta)}   (uncertainty)",
            f"  μ = {exact(self.mu)}   (complexity)",
            "",
            "  Normalization:",
            "  Ã = A;  L̃ = min(1, L/60);  C̃ = min(1, C*100);  Q̃ = min(1, Q/10);  Ũ = U;  X̃ = X",
            "  Φ = αÃ − βL̃ − γC̃ − δQ̃ − ηŨ − μX̃",
            "",
        ]
        if not attributes:
            lines.append("--- 4. Variables (per candidate) ---")
            lines.append("  (no candidates)")
            if timings:
                lines.append("")
                lines.append("--- Timing ---")
                for k, v in timings.items():
                    lines.append(f"  {k} = {v}")
            lines.append("")
            lines.append("========== End solver output ==========")
            return "\n".join(lines)

        lines.append("--- 4. Variables (exact values per candidate) ---")
        for i, a in enumerate(attributes):
            lines.append(f"  Candidate {i}:")
            lines.append(f"    A = {exact(a.accuracy)}")
            lines.append(f"    L = {exact(a.latency)}   (time taken for this candidate, sec)")
            lines.append(f"    C = {exact(a.cost)}")
            lines.append(f"    Q = {exact(a.compute)}")
            lines.append(f"    U = {exact(a.uncertainty)}")
            lines.append(f"    X = {exact(a.complexity)}")
            lines.append(f"    syntax_valid = {a.syntax_valid}")

        if details:
            lines.append("")
            lines.append("--- 5. Normalized (exact Ã, L̃, C̃, Q̃, Ũ, X̃) ---")
            for i, n in enumerate(details.normalized):
                na, nl, nc, nq, nu, nx = n
                lines.append(f"  Candidate {i}: Ã={exact(na)} L̃={exact(nl)} C̃={exact(nc)} Q̃={exact(nq)} Ũ={exact(nu)} X̃={exact(nx)}")

            lines.append("")
            lines.append("--- 6. Branches: feasibility (exact reason if infeasible) ---")
            for i in range(len(attributes)):
                a = attributes[i]
                feas = details.feasible[i] if i < len(details.feasible) else False
                util = details.utilities[i] if i < len(details.utilities) else 0.0
                if feas:
                    lines.append(f"  Candidate {i}: FEASIBLE   Φ = {exact(util)}")
                else:
                    reasons = self._feasibility_reasons(a)
                    reasons_str = "; ".join(reasons) if reasons else "unknown"
                    lines.append(f"  Candidate {i}: INFEASIBLE  Φ = {exact(util)}   reason: {reasons_str}")

            lines.append("")
            lines.append("--- 7. Solution (exact) ---")
            best = details.decision.selected_index
            lines.append(f"  selected_index = {best}")
            lines.append(f"  do_repair      = {details.decision.do_repair}")
            lines.append(f"  do_escalate    = {details.decision.do_escalate}")
            if details.utilities and best < len(details.utilities):
                lines.append(f"  best Φ         = {exact(details.utilities[best])}")

        if timings:
            lines.append("")
            lines.append("--- 8. Timing (seconds) ---")
            for k, v in timings.items():
                if isinstance(v, float):
                    lines.append(f"  {k} = {exact(v)}")
                else:
                    lines.append(f"  {k} = {v}")

        lines.append("")
        lines.append("========== End solver output ==========")
        return "\n".join(lines)
