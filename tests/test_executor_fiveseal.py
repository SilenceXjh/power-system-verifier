# tests/test_executor_fiveseal.py

from power_system_verifier.engine.executor import Executor
from power_system_verifier.rules.safety_rules import rule_2_no_load_disconnector, rule_3_no_energized_grounding

def test_load_disconnector_violation(simple_grid):

    executor = Executor(simple_grid, rules=[rule_2_no_load_disconnector])

    steps = [
        type("S", (), {"op": "OPEN", "target": "Disconnector1"}),
    ]

    ok, msg = executor.run(steps)

    assert ok is False
    assert "带负荷" in msg

def test_ground_when_energized(simple_grid):

    executor = Executor(simple_grid, rules=[rule_3_no_energized_grounding])

    steps = [
        type("S", (), {"op": "GROUND", "target": "Line1"}),
    ]

    ok, msg = executor.run(steps)

    assert ok is False