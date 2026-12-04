"""Order IDs are zero-based; co-located orders remain distinct vertices."""
import numpy as np


def generate_orders(seed, nodes, depot, count=40):
    pool = [v for v in nodes if v != tuple(depot)]
    draw = np.random.default_rng(seed).integers(0, len(pool), size=count)
    return [pool[int(j)] for j in draw]


def delivery_matrix(orders, depot, index, distances):
    ids = [index[tuple(depot)]] + [index[v] for v in orders]
    # Matrix index 0 is the depot; order i has matrix index i+1.
    return distances[np.ix_(ids, ids)]
