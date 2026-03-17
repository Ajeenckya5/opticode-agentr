"""Tests for Task Parser and MILP Controller."""
import pytest

from opticode_agent.parser import TaskParser, TaskSpec
from opticode_agent.controller import MILPController, ControllerDecision
from opticode_agent.predictor import CandidateAttributes


def test_task_parser_output():
    parser = TaskParser()
    spec = parser.parse("Implement binary search", language="python")
    assert isinstance(spec, TaskSpec)
    assert spec.description == "Implement binary search"
    assert spec.language == "python"


def test_controller_decide_empty():
    ctrl = MILPController()
    assert ctrl.decide([]) is None


def test_controller_decide_single():
    ctrl = MILPController()
    attrs = [
        CandidateAttributes(
            accuracy=0.9, latency=1.0, cost=0.01, compute=0.5,
            uncertainty=0.1, robustness=0.8, complexity=0.3,
            repair_gain=0.0, syntax_valid=True,
        )
    ]
    dec = ctrl.decide(attrs)
    assert dec is not None
    assert dec.selected_index == 0
