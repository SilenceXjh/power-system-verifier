class IRStep:
    def __init__(
        self,
        op,
        target=None,
        extra=None,
        preconditions=None,
        postconditions=None,
        checks=None,  # 👈 新增
    ):
        self.op = op
        self.target = target
        self.extra = extra
        self.preconditions = preconditions or []
        self.postconditions = postconditions or []
        self.checks = checks or []

class Condition:
    def __init__(self, kind, target):
        self.kind = kind  # e.g. NO_VOLTAGE, GROUNDED, OPEN, CLOSED
        self.target = target

def eval_condition(cond: Condition, grid):
    if cond.kind == "NO_VOLTAGE":
        return not grid.is_energized(cond.target)

    elif cond.kind == "GROUNDED":
        return grid.is_grounded(cond.target)

    elif cond.kind == "OPEN":
        return grid.get_state(cond.target) == "OPEN"

    elif cond.kind == "CLOSED":
        return grid.get_state(cond.target) == "CLOSED"

    else:
        raise ValueError(f"Unknown condition {cond.kind}")

def parse_condition(parts, i):
    # parts[i] = kind, parts[i+1] = target
    return Condition(parts[i], parts[i+1]), i + 2

def parse_line(line: str):
    parts = line.strip().split()
    if not parts:
        return None

    op = parts[0]

    # -------------------------
    # CHECK 指令
    # -------------------------
    if op == "CHECK":
        cond = Condition(parts[1], parts[2])
        return IRStep(op="CHECK", checks=[cond])

    # -------------------------
    # 普通操作
    # -------------------------
    target = parts[1]
    i = 2

    preconditions = []
    postconditions = []

    while i < len(parts):
        if parts[i] == "PRE":
            cond, i = parse_condition(parts, i + 1)
            preconditions.append(cond)

        elif parts[i] == "POST":
            cond, i = parse_condition(parts, i + 1)
            postconditions.append(cond)

        else:
            i += 1

    return IRStep(op, target, preconditions=preconditions, postconditions=postconditions)

def parse_file(path):
    steps = []
    with open(path) as f:
        for line in f:
            if line.startswith("#"):
                continue
            step = parse_line(line)
            if step:
                steps.append(step)
    return steps