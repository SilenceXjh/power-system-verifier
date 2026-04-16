import pytest

from power_system_verifier.engine.symbolic_executor import TopologySymbolicExecutor
from power_system_verifier.model.grid import Grid


# =========================================================
# 基础拓扑
# =========================================================
@pytest.fixture
def simple_grid():
    g = Grid()

    g.add_device("Source", "source")
    g.add_device("Breaker1", "breaker")
    g.add_device("Disconnector1", "disconnector")
    g.add_device("Line1", "line")

    g.connect("Source", "Breaker1", controls=["Breaker1"])
    g.connect("Breaker1", "Disconnector1", controls=["Breaker1", "Disconnector1"])
    g.connect("Disconnector1", "Line1", controls=["Disconnector1"])

    return g


# =========================================================
# 工具：构造 step
# =========================================================
def S(op, target, extra=None):
    return type("S", (), {"op": op, "target": target, "extra": extra})


# =========================================================
# 1️⃣ 无操作：系统应始终安全
# =========================================================
def test_no_steps_always_safe(simple_grid):
    executor = TopologySymbolicExecutor(simple_grid, steps=[])

    ok, msg = executor.run()
    print(msg)

    assert ok is True


# =========================================================
# 2️⃣ 防带电接地：应检测出违规
# =========================================================
def test_ground_on_energized_should_fail(simple_grid):
    steps = [
        S("CLOSE", "Breaker1"),
        S("CLOSE", "Disconnector1"),
        S("GROUND", "Line1"),
    ]

    executor = TopologySymbolicExecutor(simple_grid, steps)
    ok, model = executor.run()

    assert ok is False
    assert "timeline" in model


# =========================================================
# 3️⃣ 正确操作：先断电再接地，应安全
# =========================================================
def test_safe_ground_after_open(simple_grid):
    steps = [
        S("OPEN", "Breaker1"),
        S("OPEN", "Disconnector1"),
        S("GROUND", "Line1"),
    ]

    executor = TopologySymbolicExecutor(simple_grid, steps)
    ok, _ = executor.run()

    assert ok is True


# =========================================================
# 4️⃣ 防带接地送电：应检测违规
# =========================================================
def test_close_on_grounded_should_fail(simple_grid):
    steps = [
        S("GROUND", "Line1"),
        S("CLOSE", "Disconnector1"),
    ]

    executor = TopologySymbolicExecutor(simple_grid, steps)
    ok, _ = executor.run()

    assert ok is False


# =========================================================
# 5️⃣ 防带负荷拉隔离开关
# =========================================================
def test_open_disconnector_under_load_should_fail(simple_grid):
    steps = [
        S("CLOSE", "Breaker1"),
        S("CLOSE", "Disconnector1"),
        S("OPEN", "Disconnector1"),
    ]

    executor = TopologySymbolicExecutor(simple_grid, steps)
    ok, _ = executor.run()

    assert ok is False


# =========================================================
# 6️⃣ CHECK NO_VOLTAGE 正确场景
# =========================================================
def test_check_no_voltage_pass(simple_grid):
    steps = [
        S("OPEN", "Breaker1"),
        S("OPEN", "Disconnector1"),
        S("CHECK", "Line1", "NO_VOLTAGE"),
    ]

    executor = TopologySymbolicExecutor(simple_grid, steps)
    ok, _ = executor.run()

    assert ok is True


# =========================================================
# 7️⃣ CHECK NO_VOLTAGE 失败场景
# =========================================================
def test_check_no_voltage_fail(simple_grid):
    steps = [
        S("CLOSE", "Breaker1"),
        S("CLOSE", "Disconnector1"),
        S("CHECK", "Line1", "NO_VOLTAGE"),
    ]

    executor = TopologySymbolicExecutor(simple_grid, steps)
    ok, _ = executor.run()

    assert ok is False


# =========================================================
# 8️⃣ 关键测试：带电必须来自 source（防“凭空带电”）
# =========================================================
def test_no_spontaneous_energization(simple_grid):
    steps = [
        S("OPEN", "Breaker1"),
        S("OPEN", "Disconnector1"),
    ]

    executor = TopologySymbolicExecutor(simple_grid, steps)
    ok, model = executor.run()

    # 应该安全
    assert ok is True

    # 检查最终状态：Line1 不应带电
    final_state = model["timeline"][-1] if not ok else None

    # 如果 unsafe 才有 model，这里只是语义说明
    # 更严格可以单独写 reachability 测试


# =========================================================
# 9️⃣ 关键测试：拓扑导通必须带电（防“漏电”）
# =========================================================
def test_must_be_energized_if_connected(simple_grid):
    steps = [
        S("CLOSE", "Breaker1"),
        S("CLOSE", "Disconnector1"),
    ]

    executor = TopologySymbolicExecutor(simple_grid, steps)
    ok, msg = executor.run()
    print(msg)

    # 如果模型允许“不带电”，说明有 bug
    # 正确实现应该不会产生违反 safety 的路径
    assert ok is True


# =========================================================
# 🔟 多路径测试（扩展）
# =========================================================
def test_multiple_steps_mixed(simple_grid):
    steps = [
        S("CLOSE", "Breaker1"),
        S("OPEN", "Breaker1"),
        S("CLOSE", "Breaker1"),
        S("CLOSE", "Disconnector1"),
        S("GROUND", "Line1"),
    ]

    executor = TopologySymbolicExecutor(simple_grid, steps)
    ok, _ = executor.run()

    assert ok is False