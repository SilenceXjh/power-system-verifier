class Executor:
    def __init__(self, grid, rules):
        self.grid = grid
        self.rules = rules

    def apply(self, step):
        if step.op == "OPEN":
            self.grid.set_state(step.target, "OPEN")

        elif step.op == "CLOSE":
            self.grid.set_state(step.target, "CLOSED")

        elif step.op == "GROUND":
            self.grid.set_grounded(step.target, True)

        elif step.op == "UNGROUND":
            self.grid.set_grounded(step.target, False)

    def _handle_check(self, step):
        if step.op != "CHECK":
            return True, ""

        # -------------------------
        # CHECK NO_VOLTAGE
        # -------------------------
        if step.extra == "NO_VOLTAGE":
            if self.grid.is_energized(step.target):
                return False, f"{step.target} 验电失败：仍然带电"

        # -------------------------
        # CHECK GROUNDED（可扩展）
        # -------------------------
        if step.extra == "GROUNDED":
            if not self.grid.is_grounded(step.target):
                return False, f"{step.target} 未接地"

        return True, ""

    def run(self, steps):
        for i, step in enumerate(steps):
            # -------------------------
            # 1. CHECK 处理（优先）
            # -------------------------
            ok, msg = self._handle_check(step)
            if not ok:
                return False, f"Step {i+1}: {msg}"

            # -------------------------
            # 2. 五防规则
            # -------------------------
            for rule in self.rules:
                ok, msg = rule(step, self.grid)
                if not ok:
                    return False, f"Step {i+1}: {msg}"

            # -------------------------
            # 3. 执行状态变更
            # -------------------------
            self.apply(step)
        
        return True, "OK"