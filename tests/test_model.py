import json
import unittest
from itertools import combinations
from pathlib import Path
import networkx as nx
import numpy as np
from src.network import build_network
from src.orders import generate_orders, delivery_matrix
from src.batching import best_route, evaluate_route, compatibility_graph, enumerate_batches

CONFIG = json.loads((Path(__file__).parents[1]/'config.json').read_text())


class ModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph, cls.nodes, cls.index, cls.dist = build_network(CONFIG)

    def test_network_and_repeatability(self):
        g, nodes, index, d = build_network(CONFIG)
        self.assertEqual((len(g), g.number_of_edges()), (121, 220))
        self.assertTrue(nx.is_connected(g))
        self.assertEqual(list(g.edges(data=True)), list(self.graph.edges(data=True)))
        np.testing.assert_array_equal(d, self.dist)
        self.assertTrue(np.all(np.isfinite(d)) and np.all(d >= 0))
        np.testing.assert_allclose(d, d.T, atol=1e-12)
        for h in range(len(d)):
            self.assertTrue(np.all(d <= d[:, h, None] + d[h, None, :] + 1e-8))
        for u, v, a in g.edges(data=True):
            self.assertTrue(.4 <= a['length_km'] <= .6)
            self.assertAlmostEqual(a['travel_min'], 2*a['length_km'])

    def test_orders_singletons_duplicates(self):
        a = generate_orders(0, self.nodes, CONFIG['depot'])
        self.assertEqual(a, generate_orders(0, self.nodes, CONFIG['depot']))
        self.assertNotIn(tuple(CONFIG['depot']), a)
        self.assertEqual(a[:10], generate_orders(0, self.nodes, CONFIG['depot'], 10))
        m = delivery_matrix([a[0], a[0]], CONFIG['depot'], self.index, self.dist)
        b = best_route((0,), m)
        self.assertEqual(b.delays, (0,))
        self.assertAlmostEqual(b.cost, 2*m[0, 1], places=12)
        self.assertEqual(m[1, 2], 0)
        pair = best_route((0, 1), m)
        self.assertEqual(set(pair.ids), {0, 1})
        self.assertEqual(pair.route, (0, 1))  # Lexicographic tie.
        self.assertEqual(pair.total_delay, 0)

    def test_hand_path(self):
        m = np.array([[0,4,7],[4,0,3],[7,3,0]], dtype=float)
        forward = evaluate_route((0,1), m, delta=5)
        reverse = evaluate_route((1,0), m, delta=10)
        self.assertEqual(forward.travel, 14)
        self.assertEqual(forward.delays, (0,0))
        self.assertEqual(reverse.delays, (0,6))  # In route order B,A.
        self.assertIsNone(evaluate_route((1,0), m, delta=5))
        self.assertEqual(2*m[0,1] + 2*m[0,2], 22)
        self.assertTrue(compatibility_graph(m, delta=5).has_edge(0,1))

    def test_star_clique_not_sufficient(self):
        m = np.full((4,4), 10.0)
        m[0,:] = m[:,0] = 5
        np.fill_diagonal(m, 0)
        graph = compatibility_graph(m)
        self.assertEqual(graph.number_of_edges(), 3)
        self.assertIsNone(best_route((0,1,2), m))
        batches = enumerate_batches(graph, m)
        self.assertEqual(len(batches), 6)

    def test_exhaustive_candidates_and_prefix_cache(self):
        for seed in (0,1,2):
            orders = generate_orders(seed, self.nodes, CONFIG['depot'], 8)
            matrix = delivery_matrix(orders, CONFIG['depot'], self.index, self.dist)
            graph = compatibility_graph(matrix)
            cached = {b.ids: b for b in enumerate_batches(graph, matrix)}
            exhaustive = {}
            for size in range(1,5):
                for ids in combinations(range(8), size):
                    batch = best_route(ids, matrix)
                    if batch:
                        exhaustive[ids] = batch
            self.assertEqual(set(cached), set(exhaustive))
            for ids, batch in cached.items():
                self.assertAlmostEqual(batch.cost, exhaustive[ids].cost)
                self.assertEqual(batch.route, exhaustive[ids].route)
            # Independent smaller-instance construction.
            small = matrix[:6,:6]
            fresh = {b.ids: b for b in enumerate_batches(compatibility_graph(small), small)}
            filtered = {ids:b for ids,b in cached.items() if max(ids)<5}
            self.assertEqual(fresh, filtered)


if __name__ == '__main__':
    unittest.main()
