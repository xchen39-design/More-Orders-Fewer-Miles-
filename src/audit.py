"""Independent final audit: reload actual saved road data and selected routes."""
import json
from collections import Counter
from datetime import datetime, timezone
import numpy as np
import networkx as nx
from .network import load_network, build_network
from .orders import generate_orders, delivery_matrix
from .batching import Batch, best_route, compatibility_graph
from .optimize import validate_solution
from .visualize import read_csv
from .experiments import ROOT, graph_metrics, atomic_json


def main():
    out=ROOT/'results'
    meta=json.loads((out/'run_metadata.json').read_text())
    config=meta['config']
    assert meta['status']=='complete'
    graph=load_network(out/'road_edges.csv')
    nodes=sorted(graph)
    index={v:i for i,v in enumerate(nodes)}
    distance=np.zeros((len(nodes),len(nodes)))
    for u, paths in nx.all_pairs_dijkstra_path_length(graph,weight='travel_min'):
        for v, value in paths.items():
            distance[index[u],index[v]]=value
    np.testing.assert_allclose(distance,np.load(out/'road_shortest_times_min.npy'),atol=1e-12,rtol=0)
    regenerated,_,_,_=build_network(config)
    assert graph.number_of_edges()==220 and len(graph)==121
    for u,v,a in graph.edges(data=True):
        assert a==regenerated[u][v]
    order_rows=read_csv(out/'orders.csv')
    lookup={}
    for seed in config['order_seeds']:
        records=sorted([r for r in order_rows if r['seed']==seed],key=lambda r:r['order_id'])
        assert [r['order_id'] for r in records]==list(range(40))
        orders=[(r['x'],r['y']) for r in records]
        assert orders==generate_orders(seed,nodes,config['depot'])
        lookup[seed]=delivery_matrix(orders,config['depot'],index,distance)
    metrics=read_csv(out/'optimization_metrics.csv')
    stored={(r['seed'],r['n'],r['k']):r for r in metrics}
    assert len(stored)==480 and len(metrics)==480
    graph_rows=read_csv(out/'graph_metrics.csv')
    assert len(graph_rows)==120
    # Independently rebuild each E1 graph; rerun exact graph statistics only.
    for row in graph_rows:
        n=row['n']
        g=compatibility_graph(lookup[row['seed']][:n+1,:n+1],config['delta_min'])
        computed=graph_metrics(g)
        for key,value in computed.items():
            if isinstance(value,str):
                assert row[key]==value
            else:
                assert abs(row[key]-value)<1e-10
    route_records=[json.loads(line) for line in (out/'selected_batches.jsonl').read_text().splitlines()]
    route_keys=set()
    count_batches=0
    max_delay=0
    recomputed={}
    for record in route_records:
        seed,n,k=(record[key] for key in ('seed','n','k'))
        key=(seed,n,k)
        assert key not in route_keys
        route_keys.add(key)
        selected=[Batch(**{name:tuple(value) if name in ('ids','route','arrivals','delays') else value
                           for name,value in b.items()}) for b in record['batches']]
        values=validate_solution(selected,n,k,lookup[seed],config['delta_min'],config['lambda'])
        for name,value in values.items():
            assert abs(stored[key][name]-value)<1e-7
        for b in selected:
            optimum=best_route(b.ids,lookup[seed],config['delta_min'],config['lambda'])
            assert abs(optimum.cost-b.cost)<1e-8
        count_batches+=len(selected)
        max_delay=max(max_delay,values['max_delay_min'])
        recomputed[key]=values
        row=stored[key]
        if row['method']=='scipy_milp_highs' and row['certified']:
            assert row['solver_status']==0 and row['mip_gap']<=1e-10
            assert abs(values['J']*n-row['dual_bound'])<1e-5
    keff=read_csv(out/'effective_batch_size.csv')
    assert len(keff)==120
    monotonic_checks=0
    for record in keff:
        seed,n=record['seed'],record['n']
        group=[stored[(seed,n,k)] for k in (1,2,3,4)]
        if all(r['certified'] for r in group):
            js=[r['J'] for r in group]
            assert np.all(np.diff(js)<=1e-7)
            expected=next(k for k,j in enumerate(js,1) if j<=(1+config['near_optimal_tolerance'])*js[3])
            assert record['status']=='certified' and record['k_eff']==expected
            monotonic_checks+=3
        else:
            assert record['k_eff'] is None and record['status']=='missing_certification'
    assert len(route_keys)==sum(r.get('J') is not None for r in metrics)
    result=dict(status='passed',utc=datetime.now(timezone.utc).isoformat(),
                graph_rows=120,solution_rows=480,effective_rows=120,
                selected_route_records=len(route_records),selected_batches_recomputed=count_batches,
                max_extra_delay_min=max_delay,monotonic_inequalities_checked=monotonic_checks,
                exact_or_certified=sum(r['certified'] for r in metrics),
                checks=['saved network vs regeneration','all-pairs Dijkstra from saved edge weights',
                        'order draws vs regeneration','all 120 E1 metrics recomputed',
                        'each selected partition covers each order once',
                        'all arrivals delays travel and objectives recomputed',
                        'each selected batch route reoptimized by scalar permutation enumeration',
                        'ILP certificates reconcile primal and dual bounds',
                        'nested-limit objective monotonicity','all per-instance effective limits recomputed'])
    atomic_json(out/'audit.json',result)
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
