class IRStep:
    def __init__(self, op, target, extra=None):
        self.op = op
        self.target = target
        self.extra = extra

def parse_line(line: str):
    parts = line.strip().split()

    if not parts:
        return None

    op = parts[0]

    if op == "CHECK":
        return IRStep(op, parts[2], extra=parts[1])
    else:
        return IRStep(op, parts[1])

def parse_file(path):
    steps = []
    with open(path) as f:
        for line in f:
            step = parse_line(line)
            if step:
                steps.append(step)
    return steps