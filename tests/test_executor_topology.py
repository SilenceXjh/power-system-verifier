# tests/test_executor_topology.py

from power_system_verifier.engine.executor import Executor
from power_system_verifier.rules.safety_rules import *

def test_energized_propagation(simple_grid):

    executor = Executor(simple_grid, rules=[])

    # 不操作 → 默认应该带电
    assert simple_grid.is_energized("Line1") is True


def test_cut_off(simple_grid):

    executor = Executor(simple_grid, rules=[])

    steps = [
        type("S", (), {"op": "OPEN", "target": "Breaker1"}),
    ]

    executor.run(steps)

    assert simple_grid.is_energized("Line1") is False


def test_ground_blocks_energy(simple_grid):

    executor = Executor(simple_grid, rules=[])

    steps = [
        type("S", (), {"op": "OPEN", "target": "Breaker1"}),
        type("S", (), {"op": "GROUND", "target": "Line1"}),
    ]

    ok, msg = executor.run(steps)

    assert simple_grid.is_grounded("Line1") is True