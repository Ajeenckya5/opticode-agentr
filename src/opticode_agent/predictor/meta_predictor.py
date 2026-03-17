"""
Module D: Meta-Predictor
Per-candidate A (accuracy), L (latency), C (cost), Q (compute), U (uncertainty),
H (robustness), X (complexity), G (repair gain), V_syn (syntax validity).
"""
import ast
from dataclasses import dataclass
from typing import List, Optional

from ..generator.candidate_generator import GenerationResult
from ..verifier.verifier_stack import VerificationResult


@dataclass
class CandidateAttributes:
    """Predicted/observed attributes for one candidate (normalized or raw)."""

    accuracy: float
    latency: float
    cost: float
    compute: float
    uncertainty: float
    robustness: float
    complexity: float
    repair_gain: float
    syntax_valid: bool


class MetaPredictor:
    """Predicts or derives A, L, C, Q, U, H, X, G, V_syn from generation + verification."""

    def predict(
        self,
        generation_results: List[GenerationResult],
        verification_results: Optional[List[VerificationResult]] = None,
    ) -> List[CandidateAttributes]:
        """One CandidateAttributes per candidate (heuristic or learned)."""
        out: List[CandidateAttributes] = []
        verification_results = verification_results or []
        for i, gen in enumerate(generation_results):
            ver = verification_results[i] if i < len(verification_results) else None
            attr = self._one_candidate(gen, ver)
            out.append(attr)
        return out

    def _one_candidate(
        self,
        gen: GenerationResult,
        ver: Optional[VerificationResult],
    ) -> CandidateAttributes:
        syntax_valid = ver.syntax_ok if ver else False
        # Accuracy: from verification stages (syntax, compile, lint, tests)
        if not ver:
            accuracy = 0.2
        else:
            passed = sum([ver.syntax_ok, ver.compile_ok, ver.lint_ok, ver.tests_ok])
            accuracy = 0.2 + 0.2 * passed  # 0.2, 0.4, 0.6, 0.8, or 1.0

        # Uncertainty: stronger, multi-factor (verification + code + tests/lint)
        uncertainty = self._estimate_uncertainty(gen, ver)

        # Complexity: derived from code only (AST + structure), different per code
        complexity = self._estimate_complexity(gen.code)

        # Robustness: higher when more checks passed
        robustness = 0.3 + 0.15 * (sum([ver.syntax_ok, ver.compile_ok, ver.lint_ok, ver.tests_ok]) if ver else 0)
        return CandidateAttributes(
            accuracy=accuracy,
            latency=gen.latency_sec,
            cost=gen.cost_usd,
            compute=gen.latency_sec * 0.1,
            uncertainty=uncertainty,
            robustness=min(1.0, robustness),
            complexity=complexity,
            repair_gain=0.2 if not (ver and ver.tests_ok) else 0.0,
            syntax_valid=syntax_valid,
        )

    def _estimate_uncertainty(self, gen: GenerationResult, ver: Optional[VerificationResult]) -> float:
        """
        Stronger uncertainty: verification outcome + test/lint failure + code-based signals.
        Higher = more uncertain about correctness/quality.
        """
        # Base from how many checks passed (fewer passed -> more uncertain)
        if not ver:
            base = 0.5
        else:
            passed = sum([ver.syntax_ok, ver.compile_ok, ver.lint_ok, ver.tests_ok])
            base = max(0.05, 0.55 - 0.12 * passed)  # 0.55, 0.43, 0.31, 0.19, 0.07

        # Tests failed -> we're uncertain if the code is correct
        test_penalty = 0.18 if (ver and not ver.tests_ok) else 0.0
        # Lint failed -> quality/consistency uncertainty
        lint_penalty = 0.08 if (ver and not ver.lint_ok) else 0.0
        # Syntax/compile failed -> high uncertainty
        invalid_penalty = 0.15 if (ver and not ver.syntax_ok) else 0.0

        # Code-based: very short code or very branchy code -> more uncertainty
        code_unc = self._code_uncertainty(gen.code)
        # Latency: unusually high latency might indicate harder/uncertain generation
        latency_unc = min(0.1, gen.latency_sec / 30.0) if gen.latency_sec > 5 else 0.0

        raw = base + test_penalty + lint_penalty + invalid_penalty + code_unc + latency_unc
        return min(1.0, max(0.05, raw))

    def _code_uncertainty(self, code: str) -> float:
        """Uncertainty from code structure: very short or many branches -> higher uncertainty."""
        if not code or not code.strip():
            return 0.2
        lines = len([l for l in code.splitlines() if l.strip()])
        # Very short solutions might be incomplete or fragile
        short_penalty = 0.12 if lines < 5 else (0.06 if lines < 10 else 0.0)
        # Many branches/loops -> more paths -> harder to be confident
        try:
            tree = ast.parse(code)
            branches = sum(1 for _ in ast.walk(tree) if isinstance(_, (ast.If, ast.For, ast.While, ast.ExceptHandler)))
            branch_unc = min(0.15, branches * 0.025)
        except SyntaxError:
            branch_unc = 0.1
        return min(0.2, short_penalty + branch_unc)

    def _estimate_complexity(self, code: str) -> float:
        """
        Derive complexity from code via AST: structure, branches, nesting, size.
        Different for every code; normalized to [0.1, 1.0].
        """
        if not code or not code.strip():
            return 0.15
        try:
            tree = ast.parse(code)
            n_lines = len([l for l in code.splitlines() if l.strip()])
            # Count structural elements (each contributes differently)
            n_defs = sum(1 for _ in ast.walk(tree) if isinstance(_, ast.FunctionDef))
            n_classes = sum(1 for _ in ast.walk(tree) if isinstance(_, ast.ClassDef))
            n_ifs = sum(1 for _ in ast.walk(tree) if isinstance(_, ast.If))
            n_loops = sum(1 for _ in ast.walk(tree) if isinstance(_, (ast.For, ast.While)))
            n_tries = sum(1 for _ in ast.walk(tree) if isinstance(_, ast.Try))
            n_withs = sum(1 for _ in ast.walk(tree) if isinstance(_, ast.With))
            n_lambdas = sum(1 for _ in ast.walk(tree) if isinstance(_, ast.Lambda))
            # Nesting: approximate max depth of conditionals/loops
            max_depth = self._ast_max_control_depth(tree)

            # Weighted combination so each code gets a different score
            struct = (
                n_lines * 0.015
                + n_defs * 0.08
                + n_classes * 0.12
                + n_ifs * 0.06
                + n_loops * 0.07
                + n_tries * 0.06
                + n_withs * 0.04
                + n_lambdas * 0.03
                + max_depth * 0.05
            )
            return min(1.0, max(0.1, struct))
        except SyntaxError:
            # Fallback: line and keyword count
            lines = len([l for l in code.splitlines() if l.strip()])
            keywords = sum(
                code.count(kw) for kw in (" if ", " for ", " while ", " def ", " class ", " try:", " with ", " elif ")
            )
            raw = (lines / 35.0) + (keywords / 10.0)
            return min(1.0, max(0.1, raw))

    def _ast_max_control_depth(self, node: ast.AST, depth: int = 0) -> int:
        """Max nesting depth of control flow (if/for/while/try) in the AST."""
        control = (ast.If, ast.For, ast.While, ast.With, ast.Try)
        current = depth + (1 if isinstance(node, control) else 0)
        max_d = current
        for child in ast.iter_child_nodes(node):
            max_d = max(max_d, self._ast_max_control_depth(child, current))
        return max_d
