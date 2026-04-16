from power_system_verifier.dsl.parser import Condition, IRStep
from power_system_verifier.engine.executor import Executor
from power_system_verifier.model.grid import Grid
from power_system_verifier.rules.safety_rules import FIVE_PREVENTIONS

def build_simple_grid():
    g = Grid()

    # -------------------------
    # 节点
    # -------------------------
    g.add_device("Source", "source")
    g.add_device("Breaker1", "breaker")
    g.add_device("Disconnector1", "disconnector")
    g.add_device("Line1", "line")

    # -------------------------
    # 拓扑（带控制）
    # Source -- Breaker1 -- Disconnector1 -- Line1
    # -------------------------
    g.connect("Source", "Breaker1", controls=["Breaker1"])
    g.connect("Breaker1", "Disconnector1", controls=["Breaker1", "Disconnector1"])
    g.connect("Disconnector1", "Line1", controls=["Disconnector1"])

    return g


def test_normal_outage_and_ground():
    g = build_simple_grid()
    executor = Executor(g, rules=[])

    steps = [
        IRStep("OPEN", "Breaker1"),
        IRStep("OPEN", "Disconnector1"),
        IRStep("CHECK", checks=[Condition("NO_VOLTAGE", "Line1")]),
        IRStep("GROUND", "Line1"),
        IRStep("CHECK", checks=[Condition("GROUNDED", "Line1")]),
    ]

    ok, msg = executor.run(steps)

    assert ok

def test_ground_without_open_should_fail():
    g = build_simple_grid()
    executor = Executor(g, rules=FIVE_PREVENTIONS)

    steps = [
        IRStep("GROUND", "Line1"),  # ❌ 还带电
    ]

    ok, msg = executor.run(steps)

    assert not ok

def test_check_no_voltage_fail():
    g = build_simple_grid()
    executor = Executor(g, rules=[])

    steps = [
        IRStep("CHECK", checks=[Condition("NO_VOLTAGE", "Line1")]),
    ]

    ok, msg = executor.run(steps)

    assert not ok
    assert "CHECK失败" in msg

def test_precondition_fail():
    g = build_simple_grid()
    executor = Executor(g, rules=[])

    steps = [
        IRStep(
            "OPEN",
            "Disconnector1",
            preconditions=[Condition("OPEN", "Breaker1")]  # 断路器必须先断
        ),
    ]

    ok, msg = executor.run(steps)

    assert not ok
    assert "前置条件失败" in msg

def test_postcondition_fail():
    g = build_simple_grid()
    executor = Executor(g, rules=[])

    steps = [
        IRStep(
            "OPEN",
            "Breaker1",
            postconditions=[Condition("CLOSED", "Breaker1")]  # 故意写错
        ),
    ]

    ok, msg = executor.run(steps)

    assert not ok
    assert "后置条件失败" in msg

def test_energized_propagation():
    g = build_simple_grid()

    # 初始：全部闭合 → 应该带电
    assert g.is_energized("Line1")

    # 断开断路器 → 不带电
    g.set_state("Breaker1", "OPEN")
    assert not g.is_energized("Line1")

def test_rule_block_ground():
    g = build_simple_grid()
    executor = Executor(g, rules=FIVE_PREVENTIONS)

    steps = [
        IRStep("GROUND", "Line1"),
    ]

    ok, msg = executor.run(steps)

    assert not ok
    assert "带电禁止接地" in msg


def test_full_flow_with_rules_and_pre():
    g = build_simple_grid()
    executor = Executor(g, rules=FIVE_PREVENTIONS)

    steps = [
        IRStep("OPEN", "Breaker1"),
        IRStep(
            "OPEN",
            "Disconnector1",
            preconditions=[Condition("OPEN", "Breaker1")]
        ),
        IRStep("CHECK", checks=[Condition("NO_VOLTAGE", "Line1")]),
        IRStep(
            "GROUND",
            "Line1",
            preconditions=[Condition("NO_VOLTAGE", "Line1")],
            postconditions=[Condition("GROUNDED", "Line1")]
        ),
    ]

    ok, msg = executor.run(steps)

    assert ok