"""E1/E2/E3 figures and descriptive summaries, exclusively from saved data."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
import networkx as nx
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .network import load_network
from .experiments import ROOT, write_csv

COLORS=['#087f8c','#dc7633','#7259a6','#236b45']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,
                     'axes.spines.top':False,'axes.spines.right':False,
                     'axes.titleweight':'bold','savefig.dpi':180})


def read_csv(path):
    with open(path,newline='',encoding='utf-8') as f:
        result=[]
        for row in csv.DictReader(f):
            for k,v in row.items():
                if v=='':
                    row[k]=None
                elif v in ('True','False'):
                    row[k]=v=='True'
                else:
                    try:
                        row[k]=float(v) if any(c in v.lower() for c in '.e') else int(v)
                    except ValueError:
                        pass
            result.append(row)
        return result


def stats(rows,metric):
    x=np.array([r[metric] for r in rows if r.get(metric) is not None],dtype=float)
    return (float(np.mean(x)),float(np.std(x,ddof=1)) if len(x)>1 else 0.,len(x)) if len(x) else (None,None,0)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--results',type=Path,default=ROOT/'results')
    args=parser.parse_args()
    out=args.results
    meta=json.loads((out/'run_metadata.json').read_text())
    assert meta['status']=='complete','Generate final figures only after complete matrix'
    assert not meta['pilot'],'Final E1/E2/E3 figures require the full formal matrix'
    config=meta['config']
    graphs=read_csv(out/'graph_metrics.csv')
    all_rows=read_csv(out/'optimization_metrics.csv')
    rows=[r for r in all_rows if r['certified']]
    effective=read_csv(out/'effective_batch_size.csv')
    ns=sorted({r['n'] for r in graphs})
    ks=[1,2,3,4]
    figures=out/'figures'
    figures.mkdir(exist_ok=True)
    summary=[]

    def aggregate(level,group,metric,subset,expected):
        mean,sd,count=stats(subset,metric)
        summary.append(dict(aggregation_level=level,group=group,metric=metric,
                            mean=mean,SD=sd,count=count,expected_count=expected,
                            missing_count=expected-count))
        return mean,sd

    def save(fig,name):
        fig.savefig(figures/(name+'.png'),bbox_inches='tight')
        fig.savefig(figures/(name+'.svg'),bbox_inches='tight')
        plt.close(fig)

    def series(subset,xfield,values,metric):
        means,sds=[],[]
        for x in values:
            mean,sd,_=stats([r for r in subset if r[xfield]==x],metric)
            means.append(np.nan if mean is None else mean)
            sds.append(np.nan if sd is None else sd)
        return means,sds

    seed_count=meta['independent_blocks']
    graph_names=['edge_count','mean_degree','edge_density','matching_ratio',
                 'maximum_matching_size','min_pair_trip_count','clique_number','isolated_fraction']
    solution_names=['C','D','J','B_count','average_actual_batch_size','max_delay_min',
                    'relative_objective_improvement','relative_travel_savings','marginal_objective_gain']
    for n in ns:
        for name in graph_names:
            aggregate('E1',f'n={n}',name,[r for r in graphs if r['n']==n],seed_count)
        for k in ks:
            for name in solution_names:
                if name=='marginal_objective_gain' and k==1:
                    continue
                aggregate('E2' if n==30 else 'E3',f'n={n};k={k}',name,
                          [r for r in rows if r['n']==n and r['k']==k],seed_count)
        certified=[r for r in effective if r['n']==n and r['status']=='certified']
        for j in ks:
            indicators=[{'indicator':int(r['k_eff']==j)} for r in certified]
            aggregate('E3_effective',f'n={n};k_eff={j}','indicator',indicators,seed_count)
        aggregate('E3_effective',f'n={n}','k_eff',certified,seed_count)
        aggregate('E3_effective',f'n={n}','pair_limit_within_2pct',
                  [dict(pair_limit_within_2pct=int(r['k_eff']<=2)) for r in certified],seed_count)
    # Paired endpoints across the same 30 order seeds, not 120 independent samples.
    paired=[]
    if 10 in ns and 40 in ns:
        for seed in config['order_seeds']:
            subset=[r for r in rows if r['seed']==seed and r['k']==4]
            lookup={r['n']:r for r in subset}
            if 10 in lookup and 40 in lookup:
                pair=dict(seed=seed,improvement_change=lookup[40]['relative_objective_improvement']-
                          lookup[10]['relative_objective_improvement'],
                          marginal4_change=(lookup[40]['marginal_objective_gain']-
                          lookup[10]['marginal_objective_gain']) if all(
                          lookup[n].get('marginal_objective_gain') is not None for n in (10,40)) else None)
                erows={r['n']:r for r in effective if r['seed']==seed and r['status']=='certified'}
                pair['effective_limit_change']=erows[40]['k_eff']-erows[10]['k_eff'] if 10 in erows and 40 in erows else None
                paired.append(pair)
        for metric in ('improvement_change','marginal4_change','effective_limit_change'):
            aggregate('E3_paired','n40-minus-n10;k=4',metric,paired,seed_count)
        write_csv(out/'paired_demand_changes.csv',paired)
    write_csv(out/'summary_tables.csv',summary)

    road=load_network(out/'road_edges.csv')
    positions={v:(v[0]*config['node_spacing_km'],v[1]*config['node_spacing_km']) for v in road}
    depot=tuple(config['depot'])
    example_seed=config['example_seed']
    order_rows=[r for r in read_csv(out/'orders.csv') if r['seed']==example_seed]
    locations={r['order_id']:(r['x'],r['y']) for r in order_rows}
    example_n=config['example_n']

    def road_background(ax,title):
        nx.draw_networkx_edges(road,positions,ax=ax,width=.65,edge_color='#ced4d7')
        ax.scatter(*positions[depot],s=130,marker='*',c='#bc3e2a',zorder=6)
        ax.annotate('Ichiban (fictional)',positions[depot],xytext=(7,8),textcoords='offset points',fontsize=9,zorder=8)
        ax.set(title=title,xlabel='Nominal x (km)',ylabel='Nominal y (km)',aspect='equal')
        ax.tick_params(left=True,bottom=True,labelleft=True,labelbottom=True)

    fig,ax=plt.subplots(figsize=(7,6))
    road_background(ax,f'Synthetic road network and orders (seed {example_seed}, n={example_n})')
    counts=Counter(locations[i] for i in range(example_n))
    ax.scatter([positions[v][0] for v in counts],[positions[v][1] for v in counts],
               s=[45+25*(c-1) for c in counts.values()],c=COLORS[0],zorder=5)
    for node in counts:
        label=','.join(str(i) for i in range(example_n) if locations[i]==node)
        ax.annotate(label,positions[node],xytext=(4,-12),textcoords='offset points',fontsize=8)
    fig.text(.5,.01,'All locations simulated; labels are order IDs. Edge lengths are sampled, not Euclidean.',ha='center',fontsize=9)
    save(fig,'01_synthetic_network')

    # Compatibility graphs are reconstructed from saved shortest times and order locations.
    from .batching import compatibility_graph
    from .orders import delivery_matrix
    nodes=sorted(road)
    index={v:i for i,v in enumerate(nodes)}
    distances=np.load(out/'road_shortest_times_min.npy')
    matrix=delivery_matrix([locations[i] for i in range(40)],depot,index,distances)
    fig,axes=plt.subplots(1,2,figsize=(12,5.5))
    for ax,n in zip(axes,(min(ns),max(ns))):
        g=compatibility_graph(matrix[:n+1,:n+1],config['delta_min'])
        pos=nx.circular_layout(g)
        nx.draw_networkx(g,pos,ax=ax,node_color=COLORS[0],node_size=160 if n>20 else 430,
                         font_color='white',font_size=7,edge_color='#aab8be',width=.5,alpha=.9)
        ax.set_title(f'Synthetic compatibility graph: n={n}\nseed {example_seed}; {g.number_of_edges()} edges')
        ax.axis('off')
    save(fig,'02_compatibility_graphs')

    pooled=sum(r['edge_count'] for r in graphs if r['n']==max(ns))/(seed_count*max(ns)*(max(ns)-1)/2)
    fig,axes=plt.subplots(2,2,figsize=(11,8),layout='constrained')
    for ax,metric,label in zip(axes.flat,['mean_degree','edge_density','matching_ratio','clique_number'],
                              ['Mean degree','Edge density (fraction)','Maximum matching coverage (fraction)','Exact clique number']):
        means,sds=series(graphs,'n',ns,metric)
        ax.errorbar(ns,means,yerr=sds,color=COLORS[0],marker='o',capsize=4,label='Simulation mean ± SD')
        ax.set(xlabel='Simultaneously ready orders n',ylabel=label,xticks=ns)
        if metric=='mean_degree':
            ax.plot(ns,[(n-1)*pooled for n in ns],'--',color=COLORS[1],label=f'(n−1)p; fitted p={pooled:.3f}')
            ax.legend(fontsize=9)
        if metric in ('edge_density','matching_ratio'):
            ax.set_ylim(0,1.05)
    fig.suptitle('E1 · Graph structure on one synthetic map (30 paired order-seed blocks)')
    save(fig,'03_E1_graph_structure')
    fig,axes=plt.subplots(1,2,figsize=(10,4.5),layout='constrained')
    for ax,metric,label in zip(axes,['edge_count','isolated_fraction'],['Edge count','Isolated-order fraction']):
        means,sds=series(graphs,'n',ns,metric)
        ax.errorbar(ns,means,yerr=sds,color=COLORS[0],marker='o',capsize=4)
        ax.set(xlabel='Simultaneously ready orders n',ylabel=label,xticks=ns)
        if metric=='isolated_fraction':
            ax.set_ylim(0,1)
    fig.suptitle('E1 · Additional graph metrics (mean ± SD)')
    save(fig,'04_E1_edges_isolates')

    e2=[r for r in rows if r['n']==30]
    if e2:
        fig,axes=plt.subplots(1,3,figsize=(13,4.5),layout='constrained')
        for ax,metric,label,color in zip(axes,['C','D','J'],['Courier travel C','Extra customer delay D','Combined objective J'],COLORS):
            means,sds=series(e2,'k',ks,metric)
            ax.errorbar(ks,means,yerr=sds,marker='o',color=color,capsize=4)
            ax.set(xlabel='Permitted maximum batch size k',ylabel=label+' (min/order)',xticks=ks)
        fig.suptitle('E2 · Travel and delay at n=30 (mean ± SD across 30 seeds)')
        save(fig,'05_E2_travel_delay_objective')
        fig,axes=plt.subplots(1,3,figsize=(13,4.5),layout='constrained')
        for ax,metric,label in zip(axes,['B_count','average_actual_batch_size','max_delay_min'],
                                  ['Delivery trips (not fleet size)','Actual mean orders/trip','Maximum extra delay (min)']):
            means,sds=series(e2,'k',ks,metric)
            ax.errorbar(ks,means,yerr=sds,color=COLORS[0],marker='o',capsize=4)
            ax.set(xlabel='Permitted maximum batch size k',ylabel=label,xticks=ks)
        save(fig,'06_E2_trip_metrics')

    fig,axes=plt.subplots(1,2,figsize=(12,5),layout='constrained')
    for n,color in zip(ns,COLORS):
        subset=[r for r in rows if r['n']==n]
        mean,sd=series(subset,'k',ks,'relative_objective_improvement')
        axes[0].errorbar(ks,np.array(mean)*100,yerr=np.array(sd)*100,color=color,marker='o',capsize=3,label=f'n={n}')
        mean,sd=series(subset,'k',[2,3,4],'marginal_objective_gain')
        axes[1].errorbar([2,3,4],mean,yerr=sd,color=color,marker='o',capsize=3,label=f'n={n}')
    axes[0].set(xlabel='Permitted maximum batch size k',ylabel='Objective improvement over k=1 (%)',xticks=ks)
    axes[1].set(xlabel='New permitted maximum batch size k',ylabel='Marginal objective gain (min/order)',xticks=[2,3,4])
    for ax in axes:
        ax.legend()
    fig.suptitle('E3 · Demand and value of larger batches (mean ± SD)')
    save(fig,'07_E3_improvements_marginals')

    fig,ax=plt.subplots(figsize=(8,5),layout='constrained')
    bottom=np.zeros(len(ns))
    for j,color in zip(ks,COLORS):
        shares=[]
        for n in ns:
            sub=[r for r in effective if r['n']==n and r['status']=='certified']
            shares.append(sum(r['k_eff']==j for r in sub)/len(sub) if sub else 0)
        bars=ax.bar([str(n) for n in ns],shares,bottom=bottom,color=color,label=f'k_eff={j}')
        for b,share,base in zip(bars,shares,bottom):
            if share:
                center=b.get_x()+b.get_width()/2
                if share<.08:
                    ax.annotate(f'{share:.1%}',xy=(center,base+share/2),xytext=(0,25),
                                textcoords='offset points',ha='center',va='center',color='black',
                                bbox=dict(boxstyle='round,pad=.15',facecolor='white',edgecolor='none'),
                                arrowprops=dict(arrowstyle='-',color='black',lw=.8))
                else:
                    ax.text(center,base+share/2,f'{share:.0%}',ha='center',va='center',color='white')
        bottom+=np.array(shares)
    ax.set(xlabel='Simultaneously ready orders n',ylabel='Fraction of certified instances',ylim=(0,1),
           title='E3 · Smallest limit within 2% of the k=4 optimum')
    ax.legend(loc='upper left',bbox_to_anchor=(1,1))
    save(fig,'08_E3_effective_limit_distribution')

    routes=[json.loads(line) for line in (out/'selected_batches.jsonl').read_text().splitlines()]
    example=[r for r in routes if r['seed']==example_seed and r['n']==example_n and r['k'] in (1,4)]
    fig,axes=plt.subplots(1,2,figsize=(13,6))
    palette=plt.get_cmap('tab20')
    for ax,item in zip(axes,sorted(example,key=lambda r:r['k'])):
        road_background(ax,f'Seed {example_seed}, n={example_n}: limit k={item["k"]}\n{len(item["batches"])} trips; saved selected routes')
        for j,b in enumerate(item['batches']):
            stops=[depot]+[locations[i] for i in b['route']]+[depot]
            for leg,(u,v) in enumerate(zip(stops,stops[1:])):
                path=nx.shortest_path(road,u,v,weight='travel_min')
                if len(path)>1:
                    xy=np.array([positions[node] for node in path])
                    ax.plot(xy[:,0],xy[:,1],color=palette(j%20),lw=2,alpha=.62)
        for i in range(example_n):
            xy=positions[locations[i]]
            ax.scatter(*xy,c='white',s=35,edgecolors='#303c42',zorder=7)
        for node in counts:
            ax.annotate(','.join(str(i) for i in range(example_n) if locations[i]==node),
                        positions[node],xytext=(3,-12),textcoords='offset points',fontsize=8,zorder=8)
    fig.subplots_adjust(bottom=.24,wspace=.25)
    fig.text(.5,.025,'Synthetic map. Colors distinguish trips; shared road segments and return paths overlap.\n'
             'All paths use saved edge travel times; nominal positions do not encode sampled lengths.',ha='center',fontsize=10)
    save(fig,'09_example_actual_shortest_routes')
    write_report(out,graphs,rows,effective,paired,meta,pooled)
    print(f'Generated {len(list(figures.glob("*.png")))} figures (PNG + SVG), summary tables and results summary.')


def write_report(out,graphs,rows,effective,paired,meta,pooled):
    config=meta['config']
    ns=sorted({r['n'] for r in graphs})
    def fmt(subset,name,scale=1):
        mean,sd,count=stats(subset,name)
        return f'{mean*scale:.3f} ± {sd*scale:.3f}' if count else 'unavailable'
    lines=['# Results summary',
           '', '## Material Passport',
           'Type: synthetic code experiment; status: executed. Sources: saved outputs in results/.',
           'Protocol: IMPLEMENTATION_SPEC.md; no external data; E1, E2, E3 only.',
           '', '## Execution and validation',
           f"Python {meta['python']}; packages: "+', '.join(f'{k} {v}' for k,v in meta['packages'].items())+'.',
           'Commands (from project root, using .venv/Scripts/python.exe on Windows):',
           '```text','python -m unittest discover -s tests -v','python -m src.experiments --pilot',
           'python -m src.experiments','python -m src.visualize','python -m src.audit','```',
           'All 9 pre-run tests passed: network metric/units/repeatability, order prefixes and duplicates,',
           'hand path, star counterexample, exhaustive candidates and fresh-prefix caching, exhaustive',
           'partitions vs ILP and pair matching, non-cardinality weighted matching, singleton and timeout labeling.',
           'Pilot: seeds 0,1; n=10,20; 16/16 exact or solver-certified evaluations; no protocol changes.',
           f"Formal run: {meta['graph_rows']} graphs, {meta['solution_rows']} solution evaluations, "
           f"{meta['certified_solutions']} exact/certified solutions, {meta['effective_rows']} effective-limit rows.",
           'Singleton and pair solutions use exact analytical/matching methods; k=3,4 use HiGHS',
           'with zero requested MIP relative gap. Solver certification is within numerical tolerances.',
           'Mean ± sample SD uses 30 independent order-seed blocks at each setting. Demand levels are',
           'paired prefixes within a block, not 120 independent replicates. Percentage savings are',
           'computed within each seed before aggregation. Descriptive results; no hypothesis-test p-values.',
           '', '## E1: demand and graph structure',
           '| Orders n | Mean degree | Edge density | Matching coverage | Exact clique number | Isolated fraction |',
           '|---|---|---|---|---|---|']
    for n in ns:
        sub=[r for r in graphs if r['n']==n]
        lines.append(f'| {n} | '+' | '.join(fmt(sub,key) for key in
                     ('mean_degree','edge_density','matching_ratio','clique_number','isolated_fraction'))+' |')
    lines.extend([f'Pooled n=40 edge density estimates p={pooled:.6f}; the plotted degree prediction is (n−1)p.',
                  'This uses the same simulation data and is a model comparison, not independent validation.',
                  'T1 explains why the absolute number of possible partners increases without a required',
                  'increase in edge density. T2 converts maximum-cardinality matching into the minimum',
                  'trip count for pair-only batching; that is a separate objective from J.',
                  '', '## E2: travel and customer delay at n=30',
                  '| Limit k | C (min/order) | D (min/order) | J (min/order) | Trips | Actual batch size | Max extra delay (min) |',
                  '|---|---|---|---|---|---|---|'])
    for k in (1,2,3,4):
        sub=[r for r in rows if r['n']==30 and r['k']==k]
        lines.append(f'| {k} | '+' | '.join(fmt(sub,key) for key in
                     ('C','D','J','B_count','average_actual_batch_size','max_delay_min'))+' |')
    lines.extend(['','| Limit k | Objective savings (%) | Travel savings (%) | Incremental J gain (min/order) |',
                  '|---|---|---|---|'])
    for k in (1,2,3,4):
        sub=[r for r in rows if r['n']==30 and r['k']==k]
        lines.append(f'| {k} | {fmt(sub,"relative_objective_improvement",100)} | '
                     f'{fmt(sub,"relative_travel_savings",100)} | '
                     f'{fmt(sub,"marginal_objective_gain") if k>1 else "—"} |')
    lines.extend(['Only J monotonicity is guaranteed by T4; C and D are selected-optimum component values.',
                  'No uniqueness of global partitions or separate monotonicity is claimed. Routes are',
                  'selected by minimum combined cost, then total delay, then lexicographic IDs.',
                  '', '## E3: demand-dependent near-optimal limits',
                  '| Orders n | k_eff=1 | k_eff=2 | k_eff=3 | k_eff=4 | Pair limit within 2% | J savings at k=4 (%) |',
                  '|---|---|---|---|---|---|---|'])
    for n in ns:
        sub=[r for r in effective if r['n']==n and r['status']=='certified']
        counts=Counter(r['k_eff'] for r in sub)
        total=len(sub)
        shares=[f'{counts[j]}/{total} ({counts[j]/total:.1%})' if total else 'missing' for j in (1,2,3,4)]
        pairs=sum(r['k_eff']<=2 for r in sub)
        lines.append(f'| {n} | '+' | '.join(shares)+f' | {pairs}/{total} | '+
                     fmt([r for r in rows if r['n']==n and r['k']==4],'relative_objective_improvement',100)+' |')
    lines.extend(['','| Orders n | ΔJ2 | ΔJ3 | ΔJ4 (all min/order; mean ± SD) |','|---|---|---|---|'])
    for n in ns:
        lines.append(f'| {n} | '+' | '.join(fmt([r for r in rows if r['n']==n and r['k']==k],
                     'marginal_objective_gain') for k in (2,3,4))+' |')
    if paired:
        increase=sum(r['improvement_change']>0 for r in paired)
        lines.extend([f'Paired n=40 minus n=10 change in relative k=4 savings: '
                      f'{fmt(paired,"improvement_change",100)} percentage points (N={len(paired)} blocks); '
                      f'positive in {increase}/{len(paired)} blocks.',
                      f'Paired change in the marginal benefit of k=4 over k=3: '
                      f'{fmt(paired,"marginal4_change")} min/order; positive in '
                      f'{sum(r["marginal4_change"] is not None and r["marginal4_change"]>0 for r in paired)}/'
                      f'{sum(r["marginal4_change"] is not None for r in paired)} certified paired blocks.',
                      f'Paired change in effective limit: {fmt(paired,"effective_limit_change")}.'])
    # State support based on actual endpoints; do not force a positive result.
    keff={n:stats([r for r in effective if r['n']==n and r['status']=='certified'],'k_eff')[0] for n in ns}
    if paired and all(keff[n] is not None for n in (10,40)):
        change=stats(paired,'improvement_change')[0]
        support='supported descriptively under this model' if change>0 and keff[40]>keff[10] else 'mixed or not supported by both endpoints'
        lines.extend([f'H3 is {support}; this is a conditional simulation result, not a claim about real demand.',
                      '', '## Main finding',
                      f'On the fixed synthetic map, mean relative objective savings at k=4 rise from '
                      f'{fmt([r for r in rows if r["n"]==10 and r["k"]==4],"relative_objective_improvement",100)}% '
                      f'at n=10 to {fmt([r for r in rows if r["n"]==40 and r["k"]==4],"relative_objective_improvement",100)}% '
                      f'at n=40 (mean ± SD; 30 paired seed blocks). Mean k_eff is {keff[10]:.3f} and {keff[40]:.3f}, respectively.',
                      'T1 explains the increasing pool of possible partners; the optimization then determines',
                      'which multi-order groups actually save combined travel and delay cost. The empirical',
                      'demand trend does not follow from T1 or T4 alone.'])
    lines.extend(['', '## Limitations and implementation issues',
                  'One fixed synthetic map and central fictional depot; uniform IID customer locations;',
                  'simultaneously ready orders; constant speed; no congestion, service times, queueing,',
                  'finite fleet, driver availability, or dynamic dispatch. Every trip returns to depot.',
                  'Travel C is aggregate courier time per order, not fleet size or customer waiting time.',
                  'The conclusions depend on lambda=1, delta=10 minutes, the 2% tolerance, and cap k=4.',
                  'k_eff is relative to the best tested cap, not an optimum over caps above four.',
                  'Nominal plotting coordinates are not measured road lengths. No claims concern the real',
                  'Ichiban restaurant, Williamsburg, or observed peak-hour operations.',
                  'Default Python lacked NetworkX; a local virtual environment was installed and pinned.',
                  'An initial singleton test compared floating values with exact equality and failed at',
                  '~1e-15; corrected to an assertion at 12 decimal places before pilot/formal execution. No model change.',
                  f'Uncertified formal evaluations: {len(meta["uncertified"])}. Details: {json.dumps(meta["uncertified"])}.',
                  'No additional research experiments or parameter tuning were performed. Global ties are',
                  'not exhaustively analyzed; reported C,D describe the stored selected optimum, not a unique one.',
                  '', '## Files',
                  'Raw CSVs, JSONL selected routes, exact edge weights, orders and shortest-time matrix:',
                  '`results/`. Atomic seed checkpoints and gzip candidate caches support restartability.',
                  'Figures: `results/figures/`, each PNG and SVG. Theory: `docs/theory.md`.',
                  'See `results/audit.json` for the independent saved-data audit and `manifest_sha256.json`',
                  'for the final file hashes.'])
    (ROOT/'docs'/'results_summary.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')


if __name__=='__main__':
    main()
