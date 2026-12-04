import unittest
import numpy as np
from src.batching import compatibility_graph, enumerate_batches
from src.optimize import solve, savings_matching, validate_solution
from src.orders import generate_orders, delivery_matrix
from src.network import build_network
from test_model import CONFIG


def exhaustive_partition_cost(n, batches, k):
    by_first = {i: [] for i in range(n)}
    for b in batches:
        if len(b.ids) <= k:
            for i in b.ids:
                by_first[i].append(b)

    def recurse(remaining):
        if not remaining:
            return 0.0
        first = min(remaining)
        return min(b.cost + recurse(remaining - set(b.ids))
                   for b in by_first[first] if set(b.ids) <= remaining)
    return recurse(set(range(n)))


class OptimizationTests(unittest.TestCase):
    def test_exact_partition_and_matching(self):
        g,nodes,index,d = build_network(CONFIG)
        for seed in (0,1,2):
            orders = generate_orders(seed,nodes,CONFIG['depot'],7)
            matrix = delivery_matrix(orders,CONFIG['depot'],index,d)
            batches = enumerate_batches(compatibility_graph(matrix),matrix)
            objectives = []
            for k in (1,2,3,4):
                selected, info = solve(7,k,batches,force_ilp=(k==2))
                self.assertTrue(info['certified'])
                metrics = validate_solution(selected,7,k,matrix)
                self.assertAlmostEqual(metrics['J']*7,exhaustive_partition_cost(7,batches,k),places=7)
                objectives.append(metrics['J'])
                if k==2:
                    matched, other = solve(7,2,batches)
                    self.assertAlmostEqual(sum(b.cost for b in matched),metrics['J']*7)
            self.assertTrue(np.all(np.diff(objectives)<=1e-7))

    def test_weight_not_cardinality(self):
        # The one central pair saves 10; two outside pairs save only 2 in total.
        singles = {i:10 for i in range(4)}
        pairs = {(0,1):19, (1,2):10, (2,3):19, (0,3):25}
        self.assertEqual(savings_matching(singles,pairs),[(1,2)])

    def test_single_order_metrics(self):
        matrix=np.array([[0,4],[4,0]],dtype=float)
        batches=enumerate_batches(compatibility_graph(matrix),matrix)
        selected,info=solve(1,1,batches)
        m=validate_solution(selected,1,1,matrix)
        self.assertEqual((m['C'],m['D'],m['J'],m['B_count']),(8,0,8,1))

    def test_timeout_not_certified(self):
        from unittest.mock import patch
        from types import SimpleNamespace
        matrix=np.array([[0,4],[4,0]],dtype=float)
        batches=enumerate_batches(compatibility_graph(matrix),matrix)
        fake=SimpleNamespace(x=np.array([1.]),fun=8.,status=1,message='Time limit',
                             mip_gap=.1,mip_dual_bound=7.)
        with patch('src.optimize.milp',return_value=fake):
            selected,info=solve(1,2,batches,force_ilp=True)
        self.assertFalse(info['certified'])
        self.assertEqual(info['status'],'uncertified_incumbent')


if __name__=='__main__':
    unittest.main()
