# tests/test_executor_check.py

from power_system_verifier.engine.executor import Executor

def test_check_no_voltage(simple_grid):

    executor = Executor(simple_grid, rules=[])

    steps = [
        type("S", (), {"op": "OPEN", "target": "Breaker1"}),
        type("S", (), {"op": "CHECK", "target": "Line1", "extra": "NO_VOLTAGE"}),
    ]

    ok, msg = executor.run(steps)
    print(ok, msg)

    assert ok  # 应该通过（已断电）

def test_check_fail(simple_grid):

    executor = Executor(simple_grid, rules=[])

    steps = [
        type("S", (), {"op": "CHECK", "target": "Line1", "extra": "NO_VOLTAGE"}),
    ]

    ok, msg = executor.run(steps)

    assert ok is False
    assert "验电失败" in msg