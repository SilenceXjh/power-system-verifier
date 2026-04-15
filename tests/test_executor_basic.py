# tests/test_executor_basic.py

from power_system_verifier.dsl.parser import IRStep
from power_system_verifier.engine.executor import Executor
from power_system_verifier.rules.safety_rules import *


def test_open_close(simple_grid):

    executor = Executor(simple_grid, rules=[])

    steps = [
        # type("S", (), {"op": "OPEN", "target": "Breaker1"}),
        # type("S", (), {"op": "CLOSE", "target": "Breaker1"}),
        IRStep(op="OPEN", target="Breaker1"),
        IRStep(op="CLOSE", target="Breaker1"),
    ]

    ok, msg = executor.run(steps)

    assert ok
    assert simple_grid.get_state("Breaker1") == "CLOSED"