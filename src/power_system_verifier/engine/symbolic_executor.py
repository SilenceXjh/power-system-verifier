from z3 import *
import networkx as nx


class SymbolicExecutor:
    def __init__(self, grid, steps):
        self.grid = grid
        self.steps = steps

        self.solver = Solver()

        self.nodes = list(grid.graph.nodes)
        self.T = len(steps)

        # -------- 符号变量 --------
        self.state = {}       # True = CLOSED
        self.ground = {}      # True = 接地刀闸
        self.energized = {}   # 派生
        self.grounded = {}    # 派生

        self.violations = []

        self._declare_variables()

        # ✅ 完备传播深度
        self.K = self._compute_diameter()

    # =========================
    # 图直径（保证完备）
    # =========================
    def _compute_diameter(self):
        try:
            if nx.is_connected(self.grid.graph):
                return nx.diameter(self.grid.graph)
            else:
                return max(
                    nx.diameter(self.grid.graph.subgraph(c))
                    for c in nx.connected_components(self.grid.graph)
                )
        except:
            return len(self.nodes)

    # =========================
    # 变量声明
    # =========================
    def _declare_variables(self):
        for n in self.nodes:
            for t in range(self.T + 1):
                self.state[(n, t)] = Bool(f"s_{n}_{t}")
                self.ground[(n, t)] = Bool(f"g_{n}_{t}")
                self.energized[(n, t)] = Bool(f"e_{n}_{t}")
                self.grounded[(n, t)] = Bool(f"ge_{n}_{t}")

    # =========================
    # 边导通
    # =========================
    def edge_active(self, u, v, t):
        ctrls = self.grid.graph.edges[u, v].get("controls", [])
        if not ctrls:
            return True
        return And(*[self.state[(c, t)] for c in ctrls])

    # =========================
    # 带电传播（完备）
    # =========================
    def add_energized_constraints(self):
        K = self.K

        for t in range(self.T + 1):
            reach = {}

            for n in self.nodes:
                for k in range(K + 1):
                    reach[(n, k)] = Bool(f"r_{n}_{k}_{t}")

            # base
            for n in self.nodes:
                if self.grid.graph.nodes[n]["type"] == "source":
                    self.solver.add(reach[(n, 0)] == True)
                else:
                    self.solver.add(reach[(n, 0)] == False)

            # 传播
            for k in range(1, K + 1):
                for n in self.nodes:
                    conds = []
                    for nb in self.grid.graph.neighbors(n):
                        conds.append(
                            And(
                                reach[(nb, k - 1)],
                                self.edge_active(nb, n, t)
                            )
                        )

                    if conds:
                        self.solver.add(
                            reach[(n, k)] == Or(reach[(n, k - 1)], *conds)
                        )
                    else:
                        self.solver.add(
                            reach[(n, k)] == reach[(n, k - 1)]
                        )

            for n in self.nodes:
                self.solver.add(
                    self.energized[(n, t)] == reach[(n, K)]
                )

    # =========================
    # 接地传播（完备）
    # =========================
    def add_grounded_constraints(self):
        K = self.K

        for t in range(self.T + 1):
            reach = {}

            for n in self.nodes:
                for k in range(K + 1):
                    reach[(n, k)] = Bool(f"gr_{n}_{k}_{t}")

            # 只有接地刀闸作为源
            for n in self.nodes:
                dtype = self.grid.graph.nodes[n]["type"]

                if dtype == "earthing_switch":
                    self.solver.add(
                        reach[(n, 0)] == self.ground[(n, t)]
                    )
                else:
                    self.solver.add(
                        reach[(n, 0)] == False
                    )

            # 传播
            for k in range(1, K + 1):
                for n in self.nodes:
                    conds = []

                    for nb in self.grid.graph.neighbors(n):

                        # ❗关键：不能通过 source 传播接地
                        if self.grid.graph.nodes[nb]["type"] == "source":
                            continue

                        conds.append(
                            And(
                                reach[(nb, k - 1)],
                                self.edge_active(nb, n, t)
                            )
                        )

                    if conds:
                        self.solver.add(
                            reach[(n, k)] == Or(reach[(n, k - 1)], *conds)
                        )
                    else:
                        self.solver.add(
                            reach[(n, k)] == reach[(n, k - 1)]
                        )

            for n in self.nodes:
                self.solver.add(
                    self.grounded[(n, t)] == reach[(n, K)]
                )

    # =========================
    # 初始安全约束（关键）
    # =========================
    def add_initial_safety_constraints(self):
        for n in self.nodes:
            dtype = self.grid.graph.nodes[n]["type"]

            # ❗只有接地刀闸可以接地
            if dtype != "earthing_switch":
                self.solver.add(self.ground[(n, 0)] == False)

            # ❗禁止带电+接地
            self.solver.add(
                Not(And(
                    self.energized[(n, 0)],
                    self.grounded[(n, 0)]
                ))
            )

            # ❗电源不能接地
            if dtype == "source":
                self.solver.add(
                    Not(self.grounded[(n, 0)])
                )

    # =========================
    # 操作可行性约束（关键）
    # =========================
    def add_operation_feasibility(self, step, t):
        if step.op == "OPEN":
            self.solver.add(self.state[(step.target, t)] == True)

        elif step.op == "CLOSE":
            self.solver.add(self.state[(step.target, t)] == False)

    # =========================
    # 条件编码
    # =========================
    def encode_condition(self, cond, t):
        if cond.kind == "NO_VOLTAGE":
            return Not(self.energized[(cond.target, t)])
        elif cond.kind == "GROUNDED":
            return self.grounded[(cond.target, t)]
        elif cond.kind == "OPEN":
            return Not(self.state[(cond.target, t)])
        elif cond.kind == "CLOSED":
            return self.state[(cond.target, t)]
        else:
            raise ValueError(cond.kind)

    # =========================
    # 添加违规
    # =========================
    def add_violation(self, expr, t, target, reason):
        self.violations.append((expr, t, target, reason))

    # =========================
    # 五防规则
    # =========================
    def add_rule_violations(self, step, t):
        dtype = self.grid.graph.nodes[step.target]["type"]

        if step.op == "OPEN":
            self.add_violation(
                Not(self.state[(step.target, t)]),
                t, step.target, "重复分闸"
            )

        if step.op == "CLOSE":
            self.add_violation(
                self.state[(step.target, t)],
                t, step.target, "重复合闸"
            )

        if step.op == "OPEN" and dtype == "disconnector":
            self.add_violation(
                self.energized[(step.target, t)],
                t, step.target, "带电拉隔离开关"
            )

        if step.op == "GROUND":
            self.add_violation(
                self.energized[(step.target, t)],
                t, step.target, "带电接地"
            )

        if step.op == "CLOSE":
            self.add_violation(
                self.grounded[(step.target, t)],
                t, step.target, "接地状态合闸"
            )

        if step.op == "ENTER":
            self.add_violation(
                self.energized[(step.target, t)],
                t, step.target, "进入带电间隔"
            )

    # =========================
    # 状态转移
    # =========================
    def add_transition(self, step, t):
        for n in self.nodes:

            if step.op == "OPEN" and n == step.target:
                self.solver.add(self.state[(n, t + 1)] == False)
            elif step.op == "CLOSE" and n == step.target:
                self.solver.add(self.state[(n, t + 1)] == True)
            else:
                self.solver.add(
                    self.state[(n, t + 1)] == self.state[(n, t)]
                )

            if step.op == "GROUND" and n == step.target:
                self.solver.add(self.ground[(n, t + 1)] == True)
            elif step.op == "UNGROUND" and n == step.target:
                self.solver.add(self.ground[(n, t + 1)] == False)
            else:
                self.solver.add(
                    self.ground[(n, t + 1)] == self.ground[(n, t)]
                )

    # =========================
    # 构建
    # =========================
    def build(self):
        self.add_energized_constraints()
        self.add_grounded_constraints()

        # ✅ 初始必须安全
        self.add_initial_safety_constraints()

        for t, step in enumerate(self.steps):

            # ✅ 操作必须合理
            self.add_operation_feasibility(step, t)

            # PRE
            for cond in step.preconditions:
                self.add_violation(
                    Not(self.encode_condition(cond, t)),
                    t, cond.target, f"PRE失败 {cond.kind}"
                )

            # CHECK
            if step.op == "CHECK":
                for cond in step.checks:
                    self.add_violation(
                        Not(self.encode_condition(cond, t)),
                        t, cond.target, f"CHECK失败 {cond.kind}"
                    )
                # ✅ CHECK 不改变状态，但必须传递帧
                for n in self.nodes:
                    self.solver.add(self.state[(n, t + 1)] == self.state[(n, t)])
                    self.solver.add(self.ground[(n, t + 1)] == self.ground[(n, t)])
                continue

            # 五防
            self.add_rule_violations(step, t)

            # 转移
            self.add_transition(step, t)

            # POST
            for cond in step.postconditions:
                self.add_violation(
                    Not(self.encode_condition(cond, t + 1)),
                    t + 1, cond.target, f"POST失败 {cond.kind}"
                )

        self.solver.add(
            Or(*[v[0] for v in self.violations])
        )

    # =========================
    # 反例
    # =========================
    def extract_counterexample(self, model):
        print("\n===== 危险路径 =====")

        for expr, t, target, reason in self.violations:
            if model.eval(expr, model_completion=True):
                print(f"\n❌ Step {t}, {target}: {reason}")
                break

        for t in range(self.T + 1):
            print(f"\n--- t={t} ---")
            for n in self.nodes:
                print(
                    n,
                    model.eval(self.state[(n, t)], model_completion=True),
                    model.eval(self.ground[(n, t)], model_completion=True),
                    model.eval(self.energized[(n, t)], model_completion=True),
                    model.eval(self.grounded[(n, t)], model_completion=True),
                )

    # =========================
    # 执行
    # =========================
    def check(self):
        if self.solver.check() == sat:
            print("❌ 存在危险路径")
            model = self.solver.model()
            self.extract_counterexample(model)
            return model
        else:
            print("✅ 完全安全")
            return None