from power_system_verifier.dsl.parser import eval_condition


class Executor:
    def __init__(self, grid, rules):
        self.grid = grid
        self.rules = rules

    # -------------------------
    # 条件执行
    # -------------------------
    def eval_conditions(self, conds):
        for cond in conds:
            if not eval_condition(cond, self.grid):
                return False, f"{cond.kind} {cond.target} 不满足"
        return True, ""

    # -------------------------
    # 执行动作
    # -------------------------
    def apply(self, step):
        if step.op == "OPEN":
            self.grid.set_state(step.target, "OPEN")

        elif step.op == "CLOSE":
            self.grid.set_state(step.target, "CLOSED")

        elif step.op == "GROUND":
            self.grid.set_grounded(step.target, True)

        elif step.op == "UNGROUND":
            self.grid.set_grounded(step.target, False)

    # -------------------------
    # 主执行流程
    # -------------------------
    def run(self, steps):
        for i, step in enumerate(steps):

            # =========================
            # 1. CHECK / VERIFY（断言）
            # =========================
            if step.op == "CHECK":
                ok, msg = self.eval_conditions(step.checks)
                if not ok:
                    return False, f"Step {i+1} CHECK失败: {msg}"
                continue  # ⚠️ 不改变状态

            # =========================
            # 2. 前置条件
            # =========================
            ok, msg = self.eval_conditions(step.preconditions)
            if not ok:
                return False, f"Step {i+1} 前置条件失败: {msg}"
            
            # =========================
            # 3. 全局规则
            # =========================
            for rule in self.rules:
                ok, msg = rule(step, self.grid)
                if not ok:
                    return False, f"Step {i+1} 规则违反: {msg}"

            # =========================
            # 4. 执行动作
            # =========================
            self.apply(step)

            # =========================
            # 5. 后置条件
            # =========================
            ok, msg = self.eval_conditions(step.postconditions)
            if not ok:
                return False, f"Step {i+1} 后置条件失败: {msg}"

        return True, "OK"