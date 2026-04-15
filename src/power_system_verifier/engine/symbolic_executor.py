from z3 import *


class TopologySymbolicExecutor:
    def __init__(self, grid, steps):
        self.grid = grid
        self.steps = steps
        self.solver = Solver()

        self.devices = list(grid.graph.nodes)
        self.T = len(steps) + 1

        # -------------------------
        # 开关状态：True=CLOSED
        # -------------------------
        self.state = {
            (t, d): Bool(f"s_{t}_{d}")
            for t in range(self.T)
            for d in self.devices
        }

        # -------------------------
        # 带电状态
        # -------------------------
        self.energized = {
            (t, d): Bool(f"e_{t}_{d}")
            for t in range(self.T)
            for d in self.devices
        }

        # -------------------------
        # 接地状态（新增核心）
        # -------------------------
        self.grounded = {
            (t, d): Bool(f"g_{t}_{d}")
            for t in range(self.T)
            for d in self.devices
        }

    # =========================================================
    # 1. 初始状态（完全符号）
    # =========================================================
    def init_state(self):
        # 默认：初始是否接地也是未知（更强验证能力）
        pass

    # =========================================================
    # 2. 状态转移
    # =========================================================
    def add_transition(self):
        for t, step in enumerate(self.steps):
            for d in self.devices:

                # -------- 开关状态变化 --------
                if d == step.target:
                    if step.op == "OPEN":
                        self.solver.add(self.state[(t+1, d)] == False)
                    elif step.op == "CLOSE":
                        self.solver.add(self.state[(t+1, d)] == True)
                    else:
                        self.solver.add(self.state[(t+1, d)] == self.state[(t, d)])
                else:
                    self.solver.add(self.state[(t+1, d)] == self.state[(t, d)])

                # -------- 接地状态变化（关键） --------
                if d == step.target:
                    if step.op == "GROUND":
                        self.solver.add(self.grounded[(t+1, d)] == True)
                    elif step.op == "UNGROUND":
                        self.solver.add(self.grounded[(t+1, d)] == False)
                    else:
                        self.solver.add(self.grounded[(t+1, d)] == self.grounded[(t, d)])
                else:
                    self.solver.add(self.grounded[(t+1, d)] == self.grounded[(t, d)])

    # =========================================================
    # 3. 拓扑导通（带接地约束）
    # =========================================================
    def add_topology_constraints(self):
        graph = self.grid.graph

        for t in range(self.T):
            for node in self.devices:
                node_type = graph.nodes[node]["type"]

                # 电源恒带电（但不能接地）
                if node_type == "source":
                    self.solver.add(self.energized[(t, node)] == True)
                    self.solver.add(self.grounded[(t, node)] == False)
                    continue

                conds = []

                for nb in graph.neighbors(node):

                    # 边导通：两端 CLOSED
                    edge_on = And(
                        self.state[(t, node)],
                        self.state[(t, nb)]
                    )

                    conds.append(
                        And(
                            self.energized[(t, nb)],
                            edge_on
                        )
                    )

                # 基础带电传播
                if conds:
                    base_energized = Or(*conds)
                else:
                    base_energized = False

                # ⭐ 关键：接地抑制带电
                self.solver.add(
                    self.energized[(t, node)] ==
                    And(
                        base_energized,
                        Not(self.grounded[(t, node)])
                    )
                )

    # =========================================================
    # 4. 五防约束（完整）
    # =========================================================
    def add_safety_constraints(self):
        for t, step in enumerate(self.steps):

            # -------- 防带电接地 --------
            if step.op == "GROUND":
                self.solver.add(
                    Not(self.energized[(t, step.target)])
                )

            # -------- 防带接地送电 --------
            if step.op == "CLOSE":
                self.solver.add(
                    Not(self.grounded[(t, step.target)])
                )

            # -------- 防带负荷拉隔离开关 --------
            if step.op == "OPEN":
                dtype = self.grid.graph.nodes[step.target]["type"]
                if dtype == "disconnector":
                    self.solver.add(
                        Not(self.energized[(t, step.target)])
                    )

            # -------- CHECK NO_VOLTAGE --------
            if step.op == "CHECK" and step.extra == "NO_VOLTAGE":
                self.solver.add(
                    Not(self.energized[(t, step.target)])
                )

    # =========================================================
    # 5. 执行
    # =========================================================
    def run(self):
        self.init_state()
        self.add_transition()
        self.add_topology_constraints()
        self.add_safety_constraints()

        result = self.solver.check()

        if result == sat:
            return False, self._extract_model()
        else:
            return True, "All paths safe"

    # =========================================================
    # 6. 反例提取（升级：包含接地）
    # =========================================================
    def _extract_model(self):
        model = self.solver.model()

        result = {
            "initial_state": {},
            "timeline": []
        }

        for d in self.devices:
            result["initial_state"][d] = {
                "closed": bool(model.evaluate(self.state[(0, d)], model_completion=True)),
                "grounded": bool(model.evaluate(self.grounded[(0, d)], model_completion=True))
            }

        for t in range(self.T):
            snapshot = {}

            for d in self.devices:
                snapshot[d] = {
                    "closed": bool(model.evaluate(self.state[(t, d)], model_completion=True)),
                    "energized": bool(model.evaluate(self.energized[(t, d)], model_completion=True)),
                    "grounded": bool(model.evaluate(self.grounded[(t, d)], model_completion=True)),
                }

            result["timeline"].append(snapshot)

        return result