"""Deterministic synthetic road graph and shortest travel times (minutes)."""
import csv
import networkx as nx
import numpy as np


def build_network(config):
    size = config['grid_size']
    nodes = [(x, y) for x in range(size) for y in range(size)]
    graph = nx.Graph()
    graph.add_nodes_from(nodes)
    rng = np.random.default_rng(config['road_seed'])
    # Lexicographic nodes, then right neighbor, then up neighbor.
    for x, y in nodes:
        for v in ((x + 1, y), (x, y + 1)):
            if v[0] < size and v[1] < size:
                length = float(rng.uniform(config['edge_length_min_km'],
                                           config['edge_length_max_km']))
                graph.add_edge((x, y), v, length_km=length,
                               travel_min=60 * length / config['speed_kmh'])
    index = {v: i for i, v in enumerate(nodes)}
    distances = np.zeros((len(nodes), len(nodes)))
    for u, lengths in nx.all_pairs_dijkstra_path_length(graph, weight='travel_min'):
        for v, value in lengths.items():
            distances[index[u], index[v]] = value
    return graph, nodes, index, distances


def save_network(graph, path):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['u_x', 'u_y', 'v_x', 'v_y', 'length_km', 'travel_min'])
        for u, v, data in graph.edges(data=True):
            writer.writerow([*u, *v, data['length_km'], data['travel_min']])


def load_network(path):
    graph = nx.Graph()
    with open(path, encoding='utf-8') as f:
        for row in csv.DictReader(f):
            u = (int(row['u_x']), int(row['u_y']))
            v = (int(row['v_x']), int(row['v_y']))
            graph.add_edge(u, v, length_km=float(row['length_km']),
                           travel_min=float(row['travel_min']))
    return graph
