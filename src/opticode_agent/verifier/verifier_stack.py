"""
Module C: Verifier Stack
Syntax → compile → lint → unit tests; static-before-dynamic.
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class VerificationResult:
    """Aggregate result of running the verifier stack on one candidate."""

    syntax_ok: bool
    compile_ok: bool
    lint_ok: bool
    tests_ok: bool
    details: Dict[str, str] = field(default_factory=dict)


class VerifierStack:
    """Runs syntax, compile, lint, and unit tests in order (static before dynamic)."""

    def verify(self, code: str, language: str = "python", test_code: Optional[str] = None) -> VerificationResult:
        """Run verifiers in order; short-circuit on failure if desired."""
        # Syntax
        syntax_ok = self._check_syntax(code, language)
        if not syntax_ok:
            return VerificationResult(syntax_ok=False, compile_ok=False, lint_ok=False, tests_ok=False)

        # Compile / ast
        compile_ok = self._check_compile(code, language)
        if not compile_ok:
            return VerificationResult(syntax_ok=True, compile_ok=False, lint_ok=False, tests_ok=False)

        # Lint (e.g. pyflakes)
        lint_ok = self._check_lint(code, language)

        # Unit tests (dynamic)
        tests_ok = self._check_tests(code, language, test_code) if test_code else False

        return VerificationResult(syntax_ok=syntax_ok, compile_ok=compile_ok, lint_ok=lint_ok, tests_ok=tests_ok)

    def _check_syntax(self, code: str, language: str) -> bool:
        if language != "python":
            return True
        try:
            compile(code, "<string>", "exec")
            return True
        except SyntaxError:
            return False

    def _check_compile(self, code: str, language: str) -> bool:
        return self._check_syntax(code, language)

    def _check_lint(self, code: str, language: str) -> bool:
        try:
            import pyflakes.api
            from io import StringIO
            out = StringIO()
            pyflakes.api.check(code, "<candidate>", out)
            return True
        except Exception:
            return False

    def _check_tests(self, code: str, language: str, test_code: Optional[str]) -> bool:
        """Run test_code with candidate code in scope. Tests must use plain asserts (no pytest)."""
        if not test_code or not test_code.strip() or language != "python":
            return False
        import subprocess
        import sys
        # Combined script: run candidate first, then tests. AssertionError -> non-zero exit.
        combined = code.strip() + "\n\n" + test_code.strip()
        try:
            result = subprocess.run(
                [sys.executable, "-c", combined],
                capture_output=True,
                timeout=15,
                text=True,
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, Exception):
            return False
