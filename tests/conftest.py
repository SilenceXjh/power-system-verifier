# tests/conftest.py
import pytest
from power_system_verifier.model.grid import Grid

@pytest.fixture
def simple_grid():
    g = Grid()

    g.add_device("Source", "source")
    g.add_device("Breaker1", "breaker")
    g.add_device("Disconnector1", "disconnector")
    g.add_device("Line1", "line")

    g.connect("Source", "Breaker1", controls=["Breaker1"])
    g.connect("Breaker1", "Disconnector1", controls=["Breaker1", "Disconnector1"])
    g.connect("Disconnector1", "Line1", controls=["Disconnector1"])

    return g