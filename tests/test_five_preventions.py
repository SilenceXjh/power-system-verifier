from power_system_verifier.dsl.parser import Condition, IRStep
from power_system_verifier.engine.executor import Executor
from power_system_verifier.model.grid import Grid
from power_system_verifier.rules.safety_rules import FIVE_PREVENTIONS

def build_grid():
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

def test_rule1_no_duplicate_breaker_open():
    g = build_grid()
    executor = Executor(g, rules=FIVE_PREVENTIONS)

    steps = [
        IRStep("OPEN", "Breaker1"),
        IRStep("OPEN", "Breaker1"),  # ❌ 重复分闸
    ]

    ok, msg = executor.run(steps)

    assert not ok
    assert "禁止重复分闸" in msg

def test_rule1_no_duplicate_breaker_close():
    g = build_grid()
    executor = Executor(g, rules=FIVE_PREVENTIONS)

    steps = [
        IRStep("CLOSE", "Breaker1"),  # 初始就是 CLOSED
    ]

    ok, msg = executor.run(steps)

    assert not ok
    assert "禁止重复合闸" in msg

def test_rule2_no_load_disconnector():
    g = build_grid()
    executor = Executor(g, rules=FIVE_PREVENTIONS)

    # 初始状态：全部 CLOSED → Line 带电

    steps = [
        IRStep("OPEN", "Disconnector1"),  # ❌ 带电拉刀闸
    ]

    ok, msg = executor.run(steps)

    assert not ok
    assert "带负荷禁止拉隔离开关" in msg

def test_rule3_no_energized_grounding():
    g = build_grid()
    executor = Executor(g, rules=FIVE_PREVENTIONS)

    steps = [
        IRStep("GROUND", "Line1"),  # ❌ 带电接地
    ]

    ok, msg = executor.run(steps)

    assert not ok
    assert "带电禁止接地" in msg

def test_rule4_no_grounded_closing():
    g = build_grid()

    # 先人工接地
    g.set_state("Breaker1", "OPEN")
    g.set_grounded("Breaker1", True)

    executor = Executor(g, rules=FIVE_PREVENTIONS)

    steps = [
        IRStep("CLOSE", "Breaker1"),  # ❌ 接地状态合闸
    ]

    ok, msg = executor.run(steps)

    assert not ok
    assert "禁止合闸送电" in msg

def test_rule5_no_enter_energized_zone():
    g = build_grid()
    executor = Executor(g, rules=FIVE_PREVENTIONS)

    steps = [
        IRStep("ENTER", "Line1"),  # ❌ 带电
    ]

    ok, msg = executor.run(steps)

    assert not ok
    assert "禁止进入带电间隔" in msg

def test_full_safe_operation():
    g = build_grid()
    executor = Executor(g, rules=FIVE_PREVENTIONS)

    steps = [
        IRStep("OPEN", "Breaker1"),
        IRStep("OPEN", "Disconnector1"),
        IRStep("CHECK", checks=[Condition("NO_VOLTAGE", "Line1")]),
        IRStep("GROUND", "Line1"),
        IRStep("CHECK", checks=[Condition("GROUNDED", "Line1")]),
    ]

    ok, msg = executor.run(steps)

    assert ok

def test_precondition_and_rules_together():
    g = build_grid()
    executor = Executor(g, rules=FIVE_PREVENTIONS)

    steps = [
        IRStep("OPEN", "Breaker1"),
        IRStep(
            "OPEN",
            "Disconnector1",
            preconditions=[Condition("OPEN", "Breaker1")]
        ),
        IRStep(
            "GROUND",
            "Line1",
            preconditions=[Condition("NO_VOLTAGE", "Line1")]
        ),
    ]

    ok, msg = executor.run(steps)

    assert ok

def test_rule_checked_before_apply():
    g = build_grid()
    executor = Executor(g, rules=FIVE_PREVENTIONS)

    steps = [
        IRStep("GROUND", "Line1"),  # 应该在 apply 前被拦截
    ]

    ok, msg = executor.run(steps)

    assert not ok

    # 如果这里通过了，说明你执行顺序错了