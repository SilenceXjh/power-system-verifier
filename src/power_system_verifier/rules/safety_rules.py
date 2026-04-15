def rule_1_no_wrong_breaker_operation(step, grid):
    # 简化：防止重复操作
    if step.op in ["OPEN", "CLOSE"]:
        dtype = grid.graph.nodes[step.target]["type"]
        if dtype == "breaker":
            state = grid.get_state(step.target)

            if step.op == "OPEN" and state == "OPEN":
                return False, "断路器已分闸，禁止重复分闸"

            if step.op == "CLOSE" and state == "CLOSED":
                return False, "断路器已合闸，禁止重复合闸"

    return True, ""


def rule_2_no_load_disconnector(step, grid):
    if step.op == "OPEN":
        dtype = grid.graph.nodes[step.target]["type"]
        if dtype == "disconnector":
            if grid.is_energized(step.target):
                return False, "带负荷禁止拉隔离开关"

    return True, ""


def rule_3_no_energized_grounding(step, grid):
    if step.op == "GROUND":
        if grid.is_energized(step.target):
            return False, "带电禁止接地"

    return True, ""


def rule_4_no_grounded_closing(step, grid):
    if step.op == "CLOSE":
        # 如果该设备连接的区域已接地，则不能合闸
        if grid.is_grounded(step.target):
            return False, "已接地状态下禁止合闸送电"

    return True, ""


def rule_5_no_enter_energized_zone(step, grid):
    if step.op == "ENTER":
        if grid.is_energized(step.target):
            return False, "禁止进入带电间隔"

    return True, ""


FIVE_PREVENTIONS = [
    rule_1_no_wrong_breaker_operation,
    rule_2_no_load_disconnector,
    rule_3_no_energized_grounding,
    rule_4_no_grounded_closing,
    rule_5_no_enter_energized_zone,
]