from __future__ import annotations

from collections import defaultdict, deque


def bfs_forward(adj_list: dict[int, list[int]], start: int, max_depth: int = 10) -> list[tuple[int, int]]:
    visited = {}
    queue = deque([(start, 0)])
    result = []

    while queue:
        current, depth = queue.popleft()
        if current in visited or depth > max_depth:
            continue
        visited[current] = depth
        if current != start:
            result.append((current, depth))
        for neighbor in adj_list.get(current, []):
            if neighbor not in visited:
                queue.append((neighbor, depth + 1))

    return result


def bfs_backward(rev_adj_list: dict[int, list[int]], start: int, max_depth: int = 10) -> list[tuple[int, int]]:
    return bfs_forward(rev_adj_list, start, max_depth)


def build_adjacency(edges: list[tuple[int, int]]) -> tuple[dict[int, list[int]], dict[int, list[int]]]:
    forward = defaultdict(list)
    reverse = defaultdict(list)
    for src, tgt in edges:
        forward[src].append(tgt)
        reverse[tgt].append(src)
    return dict(forward), dict(reverse)


def topological_sort_kahn(nodes: set[int], edges: list[tuple[int, int]]) -> tuple[list[int], list[int]]:
    in_degree = {node: 0 for node in nodes}
    adj = defaultdict(list)

    for src, tgt in edges:
        adj[src].append(tgt)
        in_degree.setdefault(src, 0)
        in_degree.setdefault(tgt, 0)
        in_degree[tgt] += 1

    queue = deque([n for n in nodes if in_degree.get(n, 0) == 0])
    sorted_order = []

    while queue:
        current = queue.popleft()
        sorted_order.append(current)
        for neighbor in adj[current]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    cycle_nodes = [n for n in nodes if n not in set(sorted_order)]
    return sorted_order, cycle_nodes


def group_by_depth(sorted_nodes: list[int], edges: list[tuple[int, int]]) -> list[list[int]]:
    reverse_adj = defaultdict(list)
    for src, tgt in edges:
        reverse_adj[tgt].append(src)

    depth = {}
    for node in sorted_nodes:
        predecessors = reverse_adj.get(node, [])
        if not predecessors:
            depth[node] = 0
        else:
            depth[node] = max((depth.get(p, 0) for p in predecessors), default=0) + 1

    layers = defaultdict(list)
    for node in sorted_nodes:
        layers[depth[node]].append(node)

    return [layers[i] for i in sorted(layers.keys())]


def find_all_paths(adj_list: dict[int, list[int]], start: int, end: int, max_depth: int = 20) -> list[list[int]]:
    paths = []

    def dfs(current, path):
        if len(path) > max_depth:
            return
        if current == end:
            paths.append(list(path))
            return
        for neighbor in adj_list.get(current, []):
            if neighbor not in path:
                path.append(neighbor)
                dfs(neighbor, path)
                path.pop()

    dfs(start, [start])
    return paths
