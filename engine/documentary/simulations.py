"""Small deterministic documentary models used to generate verified visual states."""
from __future__ import annotations

import math
from collections import deque
from typing import Any


def attention_state(params: dict[str, Any]) -> dict[str, Any]:
    """Compute one scaled-dot-product attention row with an optional causal mask."""
    tokens = params["tokens"]
    query = params["query"]
    keys = params["keys"]
    values = params["values"]
    query_index = int(params["query_index"])
    if not tokens or len(keys) != len(tokens) or len(values) != len(tokens):
        raise ValueError("attention tokens, keys, and values must have the same nonzero length")
    if not 0 <= query_index < len(tokens):
        raise ValueError("attention query_index is outside the token list")
    dimension = len(query)
    if not dimension or any(len(row) != dimension for row in keys + values):
        raise ValueError("query, keys, and values must have matching nonzero dimensions")
    raw = [sum(float(q) * float(k) for q, k in zip(query, row)) / math.sqrt(dimension) for row in keys]
    masked = [score if (not params.get("causal_mask", True) or i <= query_index) else float("-inf")
              for i, score in enumerate(raw)]
    peak = max(score for score in masked if math.isfinite(score))
    exp = [math.exp(score - peak) if math.isfinite(score) else 0.0 for score in masked]
    denom = sum(exp)
    weights = [value / denom for value in exp]
    output = [sum(weights[i] * float(values[i][axis]) for i in range(len(tokens)))
              for axis in range(dimension)]
    return {"tokens": tokens, "query_index": query_index, "dimension": dimension,
            "raw_dot_products": [sum(float(q) * float(k) for q, k in zip(query, row)) for row in keys],
            "scaled_scores": raw, "masked_scores": [None if not math.isfinite(x) else x for x in masked],
            "weights": weights, "context_vector": output, "weight_sum": sum(weights),
            "masked_future_indices": [i for i in range(len(tokens)) if i > query_index]}


def breadth_first_search(graph: dict[str, list[str]], start: str, target: str) -> dict[str, Any]:
    """Return deterministic BFS visit/frontier trace and one shortest path in an unweighted graph."""
    if start not in graph or target not in graph:
        raise ValueError("BFS start and target must exist in graph")
    if any(neighbor not in graph for neighbors in graph.values() for neighbor in neighbors):
        raise ValueError("BFS graph references an unknown neighbor")
    queue = deque([start]); parent = {start: None}; distance = {start: 0}; trace = []
    while queue:
        node = queue.popleft()
        newly = []
        for neighbor in graph[node]:
            if neighbor not in parent:
                parent[neighbor] = node
                distance[neighbor] = distance[node] + 1
                queue.append(neighbor)
                newly.append(neighbor)
        trace.append({"node": node, "distance": distance[node], "queue_after": list(queue), "discovered": newly})
    path = []
    if target in parent:
        cursor: str | None = target
        while cursor is not None:
            path.append(cursor); cursor = parent[cursor]
        path.reverse()
    return {"start": start, "target": target, "trace": trace, "parent": parent,
            "distance": distance, "path": path, "edge_distance": distance.get(target)}


def event_plan(shot: dict[str, Any]) -> list[dict[str, Any]]:
    """Generate stable semantic event IDs at fractions of the measured shot duration."""
    template = shot.get("template")
    stage = shot.get("params", {}).get("stage", "")
    duration = float(shot.get("target_seconds", 0))
    rows: dict[tuple[str, str], list[tuple[str, float, str, float]]] = {
        ("network_journey", "dns"): [("dns_query", .22, "network.dns_query", .32), ("dns_answer", .76, "network.dns_answer", .30)],
        ("network_journey", "handshake"): [("tcp_syn", .20, "network.tcp_open", .30), ("tls_ready", .68, "network.tls_ready", .34)],
        ("network_journey", "payload"): [("request_sent", .28, "network.request_sent", .32), ("response_received", .78, "network.response_received", .38)],
        ("attention_heatmap", "scores"): [("scores_revealed", .34, "attention.scores_revealed", .30)],
        ("attention_heatmap", "weights"): [("weights_normalized", .58, "attention.weights_normalized", .34)],
        ("attention_heatmap", "context"): [("context_combined", .72, "attention.context_combined", .34)],
        ("bfs_frontier", "seed"): [("start_discovered", .20, "graph.node_discovered", .30)],
        ("bfs_frontier", "expand"): [("frontier_advanced", .48, "graph.frontier_advanced", .32)],
        ("bfs_frontier", "path"): [("shortest_path_found", .80, "graph.shortest_path_found", .38)],
    }
    selected = rows.get((template, stage), [])
    return [{"id": f"{shot.get('id', template)}_{suffix}", "event": event,
             "time_seconds": round(duration * fraction, 3), "position": [.5, .5],
             "intensity": intensity, "material": "illustrative"}
            for suffix, fraction, event, intensity in selected]
