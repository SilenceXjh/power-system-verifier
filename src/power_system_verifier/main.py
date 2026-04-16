from power_system_verifier.dsl.parser import parse_file
from power_system_verifier.engine.executor import Executor
from power_system_verifier.model.grid import Grid
from power_system_verifier.rules.safety_rules import FIVE_PREVENTIONS


def build_complex_grid():
    g = Grid()

    # -------------------------
    # 电源
    # -------------------------
    g.add_device("Source1", "source")
    g.add_device("Source2", "source")

    # -------------------------
    # 第一段（1101）
    # -------------------------
    g.add_device("CB1101", "breaker")
    g.add_device("QS1101", "disconnector")
    g.add_device("QS1102", "disconnector")
    g.add_device("Line1", "line")
    g.add_device("ES1101", "earthing_switch")

    # -------------------------
    # 第二段（1201）
    # -------------------------
    g.add_device("CB1201", "breaker")
    g.add_device("QS1201", "disconnector")
    g.add_device("Line2", "line")
    g.add_device("ES1201", "earthing_switch")

    # -------------------------
    # 拓扑连接（带控制）
    # -------------------------

    # 第一段
    g.connect("Source1", "CB1101", controls=["CB1101"])
    g.connect("CB1101", "QS1101", controls=["QS1101"])
    g.connect("QS1101", "Line1")
    g.connect("CB1101", "QS1102", controls=["QS1102"])

    # 接地刀闸（逻辑上连到Line）
    g.connect("Line1", "ES1101")

    # 第二段
    g.connect("Source2", "CB1201", controls=["CB1201"])
    g.connect("CB1201", "QS1201", controls=["QS1201"])
    g.connect("QS1201", "Line2")
    g.connect("Line2", "ES1201")

    return g

def main():
    # -------------------------
    # 1. 构造电网
    # -------------------------
    grid = build_complex_grid()

    # -------------------------
    # 2. 解析操作票
    # -------------------------
    steps = parse_file("examples/sample_ticket.txt")

    # -------------------------
    # 3. 创建执行器（带五防规则）
    # -------------------------
    executor = Executor(grid, rules=FIVE_PREVENTIONS)

    # -------------------------
    # 4. 执行
    # -------------------------
    ok, msg = executor.run(steps)

    # -------------------------
    # 5. 输出结果
    # -------------------------
    if ok:
        print("✅ 操作票执行成功")
    else:
        print("❌ 操作票执行失败:", msg)


if __name__ == "__main__":
    main()