import pytest

from power_system_verifier.dsl.parser import Condition, IRStep
from power_system_verifier.engine.symbolic_executor import SymbolicExecutor
from power_system_verifier.model.grid import Grid


# =========================
# 构造基础拓扑
# =========================
@pytest.fixture
def simple_grid():
    g = Grid()

    # 节点
    g.add_device("Source", "source")
    g.add_device("CB1", "breaker")
    g.add_device("Line1", "line")
    g.add_device("ES1", "earthing_switch")

    # 拓扑
    g.connect("Source", "CB1", controls=["CB1"])
    g.connect("CB1", "Line1")
    g.connect("Line1", "ES1")

    return g


# =========================
# ✅ 安全操作（应通过）
# =========================
def test_safe_operation(simple_grid):
    steps = [
        IRStep("OPEN", "CB1"),
        # IRStep("CHECK", extra=None, checks=[Condition("NO_VOLTAGE", "Line1")]),
        IRStep("GROUND", "ES1"),
    ]

    executor = SymbolicExecutor(simple_grid, steps)
    executor.build()

    result = executor.check()
    assert result is None  # 没有危险路径

def test_safe_operation_with_check(simple_grid):
    steps = [
        IRStep("OPEN", "CB1"),
        IRStep("CHECK", extra=None, checks=[Condition("NO_VOLTAGE", "Line1")]),
        IRStep("GROUND", "ES1"),
    ]

    executor = SymbolicExecutor(simple_grid, steps)
    executor.build()

    result = executor.check()
    assert result is None  # 没有危险路径


# =========================
# ❌ 带电接地（必须检测到）
# =========================
def test_energized_grounding_violation(simple_grid):
    steps = [
        IRStep("GROUND", "ES1"),
    ]

    executor = SymbolicExecutor(simple_grid, steps)
    executor.build()

    result = executor.check()
    assert result is not None  # 应该发现危险


# =========================
# ❌ 接地状态合闸
# =========================
def test_close_on_grounded_violation(simple_grid):
    steps = [
        IRStep("GROUND", "ES1"),
        IRStep("CLOSE", "CB1"),
    ]

    executor = SymbolicExecutor(simple_grid, steps)
    executor.build()

    result = executor.check()
    assert result is not None


# =========================
# ❌ 带负荷拉隔离开关
# =========================
def test_disconnector_load_violation():
    g = Grid()

    g.add_device("Source", "source")
    g.add_device("DS1", "disconnector")

    g.connect("Source", "DS1", controls=["DS1"])

    steps = [
        IRStep("OPEN", "DS1"),
    ]

    executor = SymbolicExecutor(g, steps)
    executor.build()

    result = executor.check()
    assert result is not None


# =========================
# ❌ CHECK失败
# =========================
def test_check_failure(simple_grid):
    steps = [
        IRStep("CHECK", checks=[Condition("NO_VOLTAGE", "Line1")]),
    ]

    executor = SymbolicExecutor(simple_grid, steps)
    executor.build()

    result = executor.check()
    assert result is not None


# =========================
# ❌ PRE失败
# =========================
def test_precondition_failure(simple_grid):
    steps = [
        IRStep(
            "GROUND",
            "ES1",
            preconditions=[Condition("NO_VOLTAGE", "Line1")]
        ),
    ]

    executor = SymbolicExecutor(simple_grid, steps)
    executor.build()

    result = executor.check()
    assert result is not None


# =========================
# ❌ POST失败
# =========================
def test_postcondition_failure(simple_grid):
    steps = [
        IRStep(
            "OPEN",
            "CB1",
            postconditions=[Condition("CLOSED", "CB1")]  # 故意错
        ),
    ]

    executor = SymbolicExecutor(simple_grid, steps)
    executor.build()

    result = executor.check()
    assert result is not None


# =========================
# ✅ 拓扑传播测试（核心）
# =========================
def test_energized_propagation():
    g = Grid()

    g.add_device("Source", "source")
    g.add_device("CB1", "breaker")
    g.add_device("Line1", "line")

    g.connect("Source", "CB1", controls=["CB1"])
    g.connect("CB1", "Line1")

    steps = [
        IRStep("CLOSE", "CB1"),
    ]

    executor = SymbolicExecutor(g, steps)
    executor.build()

    model = executor.check()

    # 不应该报错（无违规）
    assert model is None


# =========================
# ❌ 复杂路径传播（测试直径）
# =========================
def test_long_path_propagation():
    g = Grid()

    # 构造长链
    prev = "Source"
    g.add_device(prev, "source")

    for i in range(1, 8):
        node = f"N{i}"
        g.add_device(node, "line")
        g.connect(prev, node)
        prev = node

    g.add_device("ES1", "earthing_switch")
    g.connect(prev, "ES1")

    steps = [
        IRStep("GROUND", "ES1"),
    ]

    executor = SymbolicExecutor(g, steps)
    executor.build()

    result = executor.check()

    # 应检测到带电接地
    assert result is not None

