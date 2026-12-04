"""Shared E1/E2/E3 matrix, atomic per-seed checkpoints, certification audit."""
import argparse
import csv
import gzip
import hashlib
import importlib.metadata
import json
import os
import pickle
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
import networkx as nx
import numpy as np
from .network import build_network, save_network
from .orders import generate_orders, delivery_matrix
from .batching import compatibility_graph, enumerate_batches
from .optimize import solve, validate_solution

ROOT=Path(__file__).resolve().parents[1]


def write_csv(path, rows):
    if not rows:
        return
    fields=list(dict.fromkeys(key for row in rows for key in row))
    with open(path,'w',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def atomic_json(path, data):
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(data,indent=2,allow_nan=False),encoding='utf-8')
    tmp.replace(path)


def graph_metrics(graph):
    n=len(graph)
    edges=graph.number_of_edges()
    matching=nx.max_weight_matching(graph,maxcardinality=True,weight='unweighted')
    # Exact maximum-weight clique with unit vertex weights: branch-and-bound.
    clique,_=nx.max_weight_clique(graph,weight=None)
    return dict(edge_count=edges,mean_degree=2*edges/n,
                edge_density=2*edges/(n*(n-1)),
                maximum_matching_size=len(matching),
                matching_ratio=2*len(matching)/n,
                min_pair_trip_count=n-len(matching),
                clique_number=len(clique),clique_status='exact_branch_and_bound',
                isolated_fraction=sum(graph.degree(i)==0 for i in graph)/n)


def audit_rows(rows, ns, seeds):
    assert len(rows)==len(ns)*len(seeds)*4
    for seed in seeds:
        for n in ns:
            group=sorted([r for r in rows if r['seed']==seed and r['n']==n],key=lambda r:r['k'])
            assert [r['k'] for r in group]==[1,2,3,4]
            assert group[0]['D']==0 and group[0]['B_count']==n
            for a,b in zip(group,group[1:]):
                if a['certified'] and b['certified']:
                    assert b['J']<=a['J']+1e-7


def consolidate(out, seeds, ns, config):
    checkpoints=[json.loads((out/'checkpoints'/f'seed_{s:02d}.json').read_text())
                 for s in seeds if (out/'checkpoints'/f'seed_{s:02d}.json').exists()]
    graphs=[r for c in checkpoints for r in c['graphs']]
    rows=[r for c in checkpoints for r in c['solutions']]
    effective=[]
    for c in checkpoints:
        for n in ns:
            group=sorted([r for r in c['solutions'] if r['n']==n],key=lambda r:r['k'])
            valid=len(group)==4 and all(r['certified'] for r in group)
            values={f'J{r["k"]}':r.get('J') for r in group}
            keff=next((r['k'] for r in group if r['J'] <=
                       (1+config['near_optimal_tolerance'])*group[-1]['J']),None) if valid else None
            effective.append(dict(seed=c['seed'],n=n,k_eff=keff,
                                  status='certified' if valid else 'missing_certification',**values))
    write_csv(out/'graph_metrics.csv',graphs)
    write_csv(out/'optimization_metrics.csv',rows)
    write_csv(out/'effective_batch_size.csv',effective)
    with open(out/'selected_batches.jsonl','w',encoding='utf-8') as f:
        for c in checkpoints:
            for r in c['routes']:
                f.write(json.dumps(r,allow_nan=False)+'\n')
    return graphs,rows,effective


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--pilot',action='store_true')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--skip-tests',action='store_true',help='Only for explicit engineering use; recorded')
    args=parser.parse_args()
    config=json.loads((ROOT/'config.json').read_text())
    out=args.output or ROOT/('pilot_results' if args.pilot else 'results')
    out.mkdir(parents=True,exist_ok=True)
    (out/'checkpoints').mkdir(exist_ok=True)
    (out/'cache').mkdir(exist_ok=True)
    tests=None
    if not args.skip_tests:
        test=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],
                            cwd=ROOT,text=True,capture_output=True)
        (out/'validation_tests.txt').write_text(test.stdout+test.stderr,encoding='utf-8')
        print(test.stdout+test.stderr,flush=True)
        if test.returncode:
            raise RuntimeError('Correctness tests failed; experiments not started')
        tests=dict(returncode=test.returncode,log='validation_tests.txt')
    seeds=[0,1] if args.pilot else config['order_seeds']
    ns=[10,20] if args.pilot else config['demands']
    fingerprint=hashlib.sha256((json.dumps(config,sort_keys=True)+str(ns)).encode()).hexdigest()
    graph,nodes,index,dist=build_network(config)
    save_network(graph,out/'road_edges.csv')
    np.save(out/'road_shortest_times_min.npy',dist)
    order_rows=[]
    for seed in seeds:
        for i,v in enumerate(generate_orders(seed,nodes,config['depot'])):
            order_rows.append(dict(seed=seed,order_id=i,x=v[0],y=v[1]))
    write_csv(out/'orders.csv',order_rows)
    metadata=dict(config=config,config_fingerprint=fingerprint,pilot=args.pilot,
                  started_utc=datetime.now(timezone.utc).isoformat(),
                  command=' '.join(sys.argv),python=platform.python_version(),
                  packages={name:importlib.metadata.version(name) for name in
                            ('numpy','scipy','networkx','matplotlib')},
                  solver_options={'time_limit':config['ilp_time_limit_s'],'mip_rel_gap':0.0},
                  tests=tests,tests_skipped=args.skip_tests,deviations=[],
                  independent_blocks=len(seeds),status='running',
                  example={'seed':config['example_seed'],'n':config['example_n']},
                  node_order='lexicographic (x,y); right then up edges',
                  route_ties='exact floating cost, then delay, then lexicographic IDs',
                  global_ties='no secondary objective; selected optimum reported; uniqueness not assumed')
    atomic_json(out/'run_metadata.json',metadata)
    for seed in seeds:
        checkpoint=out/'checkpoints'/f'seed_{seed:02d}.json'
        if checkpoint.exists():
            assert json.loads(checkpoint.read_text())['fingerprint']==fingerprint
            print(f'Seed {seed}: loaded completed checkpoint',flush=True)
            continue
        start=time.perf_counter()
        orders=generate_orders(seed,nodes,config['depot'])
        matrix=delivery_matrix(orders,config['depot'],index,dist)
        full_graph=compatibility_graph(matrix,config['delta_min'],config['feasibility_tolerance'])
        cache=out/'cache'/f'seed_{seed:02d}_batches.pkl.gz'
        if cache.exists():
            with gzip.open(cache,'rb') as f:
                saved=pickle.load(f)
            assert saved['fingerprint']==fingerprint
            batches=saved['batches']
        else:
            batches=enumerate_batches(full_graph,matrix,4,config['delta_min'],
                                      config['lambda'],config['feasibility_tolerance'])
            with gzip.open(cache,'wb') as f:
                pickle.dump(dict(fingerprint=fingerprint,batches=batches),f)
        print(f'Seed {seed}: {len(batches)} feasible batches; routing {time.perf_counter()-start:.1f}s',flush=True)
        data=dict(seed=seed,fingerprint=fingerprint,graphs=[],solutions=[],routes=[])
        for n in ns:
            candidates=[b for b in batches if max(b.ids)<n]
            gmetrics=graph_metrics(full_graph.subgraph(range(n)).copy())
            for name in ('edge_density','matching_ratio','isolated_fraction'):
                assert 0<=gmetrics[name]<=1
            data['graphs'].append(dict(seed=seed,n=n,**gmetrics,
                **{f'feasible_size_{m}':sum(len(b.ids)==m for b in candidates) for m in range(1,5)}))
            baseline=None
            previous=None
            for k in config['limits']:
                selected,info=solve(n,k,candidates,config['ilp_time_limit_s'])
                row=dict(seed=seed,n=n,k=k,**info)
                if selected is not None:
                    metrics=validate_solution(selected,n,k,matrix,config['delta_min'],config['lambda'])
                    row.update(metrics)
                    if k==1:
                        baseline=metrics
                    row.update(relative_objective_improvement=(baseline['J']-metrics['J'])/baseline['J'],
                               relative_travel_savings=(baseline['C']-metrics['C'])/baseline['C'],
                               marginal_objective_gain=(previous['J']-metrics['J']) if previous is not None and
                               previous['certified'] and row['certified'] else None)
                    data['routes'].append(dict(seed=seed,n=n,k=k,status=info['status'],
                                               batches=[b.record() for b in selected]))
                data['solutions'].append(row)
                previous=row
                print(f'  n={n} k={k}: {info["status"]} J={row.get("J",float("nan")):.6f} '
                      f'gap={info["mip_gap"]} solve={info["solve_time_s"]:.2f}s',flush=True)
        audit_rows(data['solutions'],ns,[seed])
        atomic_json(checkpoint,data)
        consolidate(out,seeds,ns,config)
        print(f'Seed {seed} checkpointed ({time.perf_counter()-start:.1f}s)',flush=True)
    graphs,rows,effective=consolidate(out,seeds,ns,config)
    audit_rows(rows,ns,seeds)
    assert len(graphs)==len(seeds)*len(ns)
    assert len(effective)==len(seeds)*len(ns)
    metadata.update(status='complete',finished_utc=datetime.now(timezone.utc).isoformat(),
                    graph_rows=len(graphs),solution_rows=len(rows),effective_rows=len(effective),
                    certified_solutions=sum(r['certified'] for r in rows),
                    uncertified=[{key:r.get(key) for key in ('seed','n','k','status','mip_gap')}
                                 for r in rows if not r['certified']])
    atomic_json(out/'run_metadata.json',metadata)
    print(json.dumps({k:metadata[k] for k in ('status','graph_rows','solution_rows','certified_solutions')}),flush=True)


if __name__=='__main__':
    main()
