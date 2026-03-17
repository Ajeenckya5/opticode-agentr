"""Tests for Verifier Stack."""
import pytest

from opticode_agent.verifier import VerifierStack, VerificationResult


def test_verifier_syntax_ok():
    v = VerifierStack()
    r = v.verify("x = 1 + 2", language="python")
    assert r.syntax_ok
    assert r.compile_ok


def test_verifier_syntax_bad():
    v = VerifierStack()
    r = v.verify("x = (", language="python")
    assert not r.syntax_ok
