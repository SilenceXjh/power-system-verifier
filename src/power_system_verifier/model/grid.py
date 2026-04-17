import networkx as nx

class Grid:
    def __init__(self):
        self.graph = nx.Graph()
        self.states = {}     # CLOSED / OPEN
        self.grounded = {}   # True / False

    def add_device(self, name, dtype):
        self.graph.add_node(name, type=dtype)
        self.states[name] = "CLOSED"
        self.grounded[name] = False

    def connect(self, a, b, controls=None):
        self.graph.add_edge(a, b, controls=controls or [])

    def set_state(self, name, state):
        self.states[name] = state

    def get_state(self, name):
        return self.states[name]
    
    def set_grounded(self, name, val: bool):
        self.grounded[name] = val

    def is_ground_device(self, name):
        return self.grounded[name]   # 是否“装了接地”

    def is_grounded(self, name):
        return self.is_grounded_effective(name) # 是否“实际接地”

    def is_connected(self, a, b):
        return nx.has_path(self.graph, a, b)
    
    def is_edge_active(self, u, v):
        edge = self.graph.edges[u, v]
        ctrls = edge.get("controls", [])

        return all(self.states[c] == "CLOSED" for c in ctrls)

    def is_energized(self, target):
        sources = [n for n, d in self.graph.nodes(data=True) if d["type"] == "source"]

        visited = set()
        for source in sources:
            visited.add(source)
        stack = list(sources)

        while stack:
            node = stack.pop()

            if node == target:
                return True

            for nb in self.graph.neighbors(node):
                if nb in visited:
                    continue

                if not self.is_edge_active(node, nb):
                    continue

                visited.add(nb)
                stack.append(nb)

        return False
    
    def is_grounded_effective(self, target):
        # 1. 找所有“显式接地”的点（接地刀闸）
        grounds = [n for n in self.graph.nodes if self.grounded[n]]

        visited = set(grounds)
        stack = list(grounds)

        while stack:
            node = stack.pop()

            if node == target:
                return True

            for nb in self.graph.neighbors(node):
                if nb in visited:
                    continue

                # ⚠️ 关键：只有导通边才传播
                if not self.is_edge_active(node, nb):
                    continue

                visited.add(nb)
                stack.append(nb)

        return False