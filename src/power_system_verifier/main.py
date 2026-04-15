from dsl.parser import parse_file
from model.grid import Grid
from engine.executor import Executor
from engine.symbolic_executor import TopologySymbolicExecutor
from rules.safety_rules import FIVE_PREVENTIONS

def build_sample_grid():
    g = Grid()

    g.add_device("Source", "source")
    g.add_device("Breaker1", "breaker")
    g.add_device("Disconnector1", "disconnector")
    g.add_device("Line1", "line")

    g.connect("Source", "Breaker1", controls=["Breaker1"])
    g.connect("Breaker1", "Disconnector1", controls=["Breaker1", "Disconnector1"])
    g.connect("Disconnector1", "Line1", controls=["Disconnector1"])

    return g


def main():
    steps = parse_file("examples/sample_ticket.txt")

    grid = build_sample_grid()

    executor = Executor(grid, FIVE_PREVENTIONS)

    ok, msg = executor.run(steps)
    print("Concrete Execution:", ok, msg)

    sym = TopologySymbolicExecutor(grid, steps)
    ok, msg = sym.run()
    print("Symbolic Execution:", ok, msg)


if __name__ == "__main__":
    main()