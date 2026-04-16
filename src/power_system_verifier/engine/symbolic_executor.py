from z3 import *


class TopologySymbolicExecutor:
    def __init__(self, grid, steps):
        self.grid = grid
        self.steps = steps
        self.solver = Solver()

        self.devices = list(grid.graph.nodes)
        self.T = len(steps) + 1

        # BFS 最大深度（图直径上界）
        self.K = len(self.devices)

        # -------------------------
        # 开关状态
        # -------------------------
        self.state = {
            (t, d): Bool(f"s_{t}_{d}")
            for t in range(self.T)
            for d in self.devices
        }

        # -------------------------
        # 接地状态
        # -------------------------
        self.grounded = {
            (t, d): Bool(f"g_{t}_{d}")
            for t in range(self.T)
            for d in self.devices
        }

        # -------------------------
        # 可达性（关键）
        # -------------------------
        self.reachable = {
            (t, k, d): Bool(f"r_{t}_{k}_{d}")
            for t in range(self.T)
            for k in range(self.K)
            for d in self.devices
        }

        # -------------------------
        # 带电（由 reachable 决定）
        # -------------------------
        self.energized = {
            (t, d): Bool(f"e_{t}_{d}")
            for t in range(self.T)
            for d in self.devices
        }

    # =========================================================
    # 1. 初始状态（弱约束）
    # =========================================================
    def init_state(self):
        graph = self.grid.graph

        for t in [0]:  # 只约束初始时刻
            for d in self.devices:
                node_type = graph.nodes[d]["type"]

                # -------------------------
                # 1️⃣ source 必带电，不接地
                # -------------------------
                if node_type == "source":
                    self.solver.add(self.energized[(t, d)] == True)
                    self.solver.add(self.grounded[(t, d)] == False)

                # -------------------------
                # 2️⃣ 不能既带电又接地
                # -------------------------
                self.solver.add(
                    Not(And(
                        self.energized[(t, d)],
                        self.grounded[(t, d)]
                    ))
                )

    # =========================================================
    # 2. 状态转移
    # =========================================================
    def add_transition(self):
        for t, step in enumerate(self.steps):
            for d in self.devices:

                # -------- 开关 --------
                if d == step.target:
                    if step.op == "OPEN":
                        self.solver.add(self.state[(t+1, d)] == False)
                    elif step.op == "CLOSE":
                        self.solver.add(self.state[(t+1, d)] == True)
                    else:
                        self.solver.add(self.state[(t+1, d)] == self.state[(t, d)])
                else:
                    self.solver.add(self.state[(t+1, d)] == self.state[(t, d)])

                # -------- 接地 --------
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
    # 3. 拓扑（核心：BFS展开）
    # =========================================================
    def add_topology_constraints(self):
        graph = self.grid.graph

        for t in range(self.T):

            # -------- 初始化（k=0）--------
            for d in self.devices:
                if graph.nodes[d]["type"] == "source":
                    self.solver.add(self.reachable[(t, 0, d)] == True)
                else:
                    self.solver.add(self.reachable[(t, 0, d)] == False)

            # -------- BFS展开 --------
            for k in range(self.K - 1):
                for d in self.devices:

                    conds = []

                    for nb in graph.neighbors(d):
                        edge = graph.edges[d, nb]
                        ctrls = edge.get("controls", [])

                        # 控制设备必须 CLOSED
                        ctrl_on = []
                        for c in ctrls:
                            ctrl_on.append(self.state[(t, c)])

                        if ctrl_on:
                            edge_active = And(*ctrl_on)
                        else:
                            edge_active = True

                        conds.append(
                            And(
                                self.reachable[(t, k, nb)],
                                edge_active
                            )
                        )

                    if conds:
                        self.solver.add(
                            self.reachable[(t, k+1, d)] ==
                            Or(self.reachable[(t, k, d)], Or(*conds))
                        )
                    else:
                        self.solver.add(
                            self.reachable[(t, k+1, d)] ==
                            self.reachable[(t, k, d)]
                        )

            # -------- energized 定义 --------
            for d in self.devices:
                reachable_any = self.reachable[(t, self.K - 1, d)]

                self.solver.add(
                    self.energized[(t, d)] ==
                    And(
                        reachable_any,
                        Not(self.grounded[(t, d)])
                    )
                )

        # =========================================================
        # ⭐ 初始状态安全约束（核心新增）
        # =========================================================
        for d in self.devices:
            if self.grid.graph.nodes[d]["type"] != "source":

                # 1️⃣ 电必须有来源
                self.solver.add(
                    Implies(
                        self.energized[(0, d)],
                        self.reachable[(0, self.K - 1, d)]
                    )
                )

                # ⭐ 2️⃣ 接地不能连通电源（关键！）
                self.solver.add(
                    Implies(
                        self.grounded[(0, d)],
                        Not(self.reachable[(0, self.K - 1, d)])
                    )
                )

    # =========================================================
    # 4. 五防约束
    # =========================================================
    # def add_safety_constraints(self):
    #     for t, step in enumerate(self.steps):

    #         if step.op == "GROUND":
    #             self.solver.add(
    #                 Not(self.energized[(t, step.target)])
    #             )

    #         if step.op == "CLOSE":
    #             self.solver.add(
    #                 Not(self.grounded[(t, step.target)])
    #             )

    #         if step.op == "OPEN":
    #             dtype = self.grid.graph.nodes[step.target]["type"]
    #             if dtype == "disconnector":
    #                 self.solver.add(
    #                     Not(self.energized[(t, step.target)])
    #                 )

    #         if step.op == "CHECK" and step.extra == "NO_VOLTAGE":
    #             self.solver.add(
    #                 Not(self.energized[(t, step.target)])
    #             )
    def add_safety_constraints(self):
        violation_conditions = []  # 收集所有可能的违规

        for t, step in enumerate(self.steps):
            if step.op == "GROUND":
                # 违规：对带电设备接地
                violation_conditions.append(
                    self.energized[(t, step.target)]
                )

            if step.op == "CLOSE":
                # 违规：合接地开关
                violation_conditions.append(
                    self.grounded[(t, step.target)]
                )

            if step.op == "OPEN":
                dtype = self.grid.graph.nodes[step.target]["type"]
                if dtype == "disconnector":
                    # 违规：带电拉刀闸
                    violation_conditions.append(
                        self.energized[(t, step.target)]
                    )

            if step.op == "CHECK" and step.extra == "NO_VOLTAGE":
                violation_conditions.append(
                    self.energized[(t, step.target)]
                )

        if violation_conditions:
            # 问：是否存在某个初始状态，使得至少一个违规发生？
            self.solver.add(Or(*violation_conditions))
        else:
            # 没有操作步骤，不可能有违规，直接让 solver 无解
            self.solver.add(False)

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
    # 6. 反例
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