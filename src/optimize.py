"""Exact singleton / weighted-matching solutions and certified HiGHS ILPs."""
import time
import networkx as nx
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import csc_matrix
from .batching import evaluate_route


def savings_matching(singles, pairs):
    graph = nx.Graph()
    graph.add_nodes_from(sorted(singles))
    for (i, j), cost in sorted(pairs.items()):
        saving = singles[i] + singles[j] - cost
        if saving > 0:
            graph.add_edge(i, j, weight=saving)
    return sorted(tuple(sorted(e)) for e in nx.max_weight_matching(
        graph, maxcardinality=False, weight='weight'))


def solve(n, k, batches, time_limit=60, force_ilp=False):
    start = time.perf_counter()
    candidates = [b for b in batches if len(b.ids) <= k and max(b.ids) < n]
    lookup = {b.ids: b for b in candidates}
    info = dict(candidate_count=len(candidates), solver_status=0, mip_gap=None,
                dual_bound=None, solver_message='', certified=True)
    if k == 1:
        selected = [lookup[(i,)] for i in range(n)]
        info.update(method='analytic_singletons', status='exact_analytic')
    elif k == 2 and not force_ilp:
        pairs = savings_matching({i: lookup[(i,)].cost for i in range(n)},
                                 {b.ids: b.cost for b in candidates if len(b.ids) == 2})
        covered = {i for p in pairs for i in p}
        selected = [lookup[p] for p in pairs] + [lookup[(i,)] for i in range(n) if i not in covered]
        info.update(method='maximum_weight_matching', status='exact_matching')
    else:
        rows, cols = [], []
        for j, batch in enumerate(candidates):
            for i in batch.ids:
                rows.append(i)
                cols.append(j)
        incidence = csc_matrix((np.ones(len(rows)), (rows, cols)),
                               shape=(n, len(candidates)))
        costs = np.array([b.cost for b in candidates])
        result = milp(costs, integrality=np.ones(len(candidates)),
                      bounds=Bounds(0, 1),
                      constraints=LinearConstraint(incidence, np.ones(n), np.ones(n)),
                      options={'time_limit': time_limit, 'mip_rel_gap': 0.0})
        selected = None
        if result.x is not None:
            if np.max(np.abs(result.x - np.rint(result.x))) <= 1e-6:
                selected = [b for b, x in zip(candidates, result.x) if x > 0.5]
        gap = getattr(result, 'mip_gap', None)
        certified = bool(result.status == 0 and selected is not None and
                         gap is not None and gap <= 1e-10)
        info.update(method='scipy_milp_highs', solver_status=int(result.status),
                    solver_message=str(result.message), mip_gap=gap,
                    dual_bound=getattr(result, 'mip_dual_bound', None),
                    certified=certified,
                    status='solver_certified_optimal' if certified else
                    ('uncertified_incumbent' if selected is not None else 'no_solution'))
        if selected is not None:
            assert abs(sum(b.cost for b in selected) - result.fun) < 1e-5
    info['solve_time_s'] = time.perf_counter() - start
    return selected, info


def validate_solution(selected, n, k, matrix, delta=10, penalty=1, tol=1e-8):
    """Recalculate every route from the distance matrix; do not trust cached costs."""
    ids = [i for b in selected for i in b.ids]
    assert sorted(ids) == list(range(n)), 'Partition must cover every order exactly once'
    fresh = []
    for batch in selected:
        assert 1 <= len(batch.ids) <= k
        assert sorted(batch.route) == sorted(batch.ids)
        check = evaluate_route(batch.route, matrix, delta, penalty, tol)
        assert check is not None
        for field in ('cost', 'travel', 'total_delay', 'arrivals', 'delays'):
            assert np.allclose(getattr(batch, field), getattr(check, field), rtol=0, atol=1e-7), field
        fresh.append(check)
    travel = sum(b.travel for b in fresh)
    delay = sum(b.total_delay for b in fresh)
    return dict(C=travel/n, D=delay/n, J=(travel+penalty*delay)/n,
                travel_total_min=travel, delay_total_min=delay,
                B_count=len(fresh), average_actual_batch_size=n/len(fresh),
                max_delay_min=max(d for b in fresh for d in b.delays))
