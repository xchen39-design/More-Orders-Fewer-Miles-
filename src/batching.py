"""Clique screening is necessary only; all retained batches get exact routing."""
from dataclasses import dataclass, asdict
from itertools import permutations
import networkx as nx
import numpy as np


@dataclass
class Batch:
    ids: tuple
    route: tuple
    arrivals: tuple
    delays: tuple  # In route order, not sorted order-ID order.
    travel: float
    total_delay: float
    cost: float

    def record(self):
        return asdict(self)


def evaluate_route(route, matrix, delta=10, penalty=1, tol=1e-8):
    route = tuple(route)
    arrival, previous = 0.0, 0
    arrivals, delays = [], []
    for order in route:
        arrival += float(matrix[previous, order + 1])
        delay = arrival - float(matrix[0, order + 1])
        if delay < -tol:
            raise ValueError('Negative delay: distances are not a shortest-path metric')
        delay = max(0.0, delay)
        if delay > delta + tol:
            return None
        arrivals.append(arrival)
        delays.append(delay)
        previous = order + 1
    travel = arrival + float(matrix[previous, 0])
    total = sum(delays)
    return Batch(tuple(sorted(route)), route, tuple(arrivals), tuple(delays),
                 travel, total, travel + penalty * total)


def best_route(ids, matrix, delta=10, penalty=1, tol=1e-8):
    routes = (evaluate_route(p, matrix, delta, penalty, tol)
              for p in permutations(sorted(ids)))
    return min((b for b in routes if b is not None),
               key=lambda b: (b.cost, b.total_delay, b.route), default=None)


def compatibility_graph(matrix, delta=10, tol=1e-8):
    n = len(matrix) - 1
    graph = nx.Graph()
    graph.add_nodes_from(range(n))
    for i in range(n):
        for j in range(i + 1, n):
            first_i = matrix[0, i+1] + matrix[i+1, j+1] - matrix[0, j+1]
            first_j = matrix[0, j+1] + matrix[j+1, i+1] - matrix[0, i+1]
            if min(first_i, first_j) <= delta + tol:
                graph.add_edge(i, j)
    return graph


def bounded_cliques(graph, limit=4):
    """Emit each clique exactly once; never extend a prefix past limit."""
    adjacency = {v: set(graph[v]) for v in graph}

    def extend(prefix, candidates):
        for pos, v in enumerate(candidates):
            batch = prefix + (v,)
            yield batch
            if len(batch) < limit:
                rest = [w for w in candidates[pos+1:] if w in adjacency[v]]
                yield from extend(batch, rest)

    yield from extend((), sorted(graph))


def enumerate_batches(graph, matrix, limit=4, delta=10, penalty=1, tol=1e-8):
    """Vectorize exact permutation enumeration in bounded chunks.

    No routing heuristic: every permutation of each candidate is evaluated.
    NumPy lexsort breaks exact cost ties by total delay, then route IDs.
    """
    by_size = {m: [] for m in range(1, limit+1)}
    for ids in bounded_cliques(graph, limit):
        by_size[len(ids)].append(ids)
    output = []
    for m, candidates in by_size.items():
        perms = np.array(list(permutations(range(m))), dtype=int)
        for start in range(0, len(candidates), 2048):
            ids = np.asarray(candidates[start:start+2048], dtype=int)
            visits = ids[:, perms]  # candidate x permutation x stop
            arrival = matrix[0, visits[:, :, 0]+1].copy()
            arrivals = [arrival.copy()]
            for j in range(1, m):
                arrival = arrival + matrix[visits[:, :, j-1]+1, visits[:, :, j]+1]
                arrivals.append(arrival.copy())
            arrivals = np.stack(arrivals, axis=2)
            delays = arrivals - matrix[0, visits+1]
            if np.min(delays) < -tol:
                raise ValueError('Invalid distance metric')
            delays = np.maximum(delays, 0)
            feasible = np.all(delays <= delta + tol, axis=2)
            total = np.sum(delays, axis=2)
            travel = arrivals[:, :, -1] + matrix[visits[:, :, -1]+1, 0]
            costs = np.where(feasible, travel + penalty * total, np.inf)
            ranks = np.broadcast_to(np.arange(len(perms)), costs.shape)
            winners = np.lexsort((ranks, total, costs), axis=1)[:, 0]
            for row, winner in enumerate(winners):
                if np.isfinite(costs[row, winner]):
                    output.append(Batch(tuple(map(int, ids[row])),
                                        tuple(map(int, visits[row, winner])),
                                        tuple(map(float, arrivals[row, winner])),
                                        tuple(map(float, delays[row, winner])),
                                        float(travel[row, winner]),
                                        float(total[row, winner]),
                                        float(costs[row, winner])))
    return sorted(output, key=lambda b: (len(b.ids), b.ids))
