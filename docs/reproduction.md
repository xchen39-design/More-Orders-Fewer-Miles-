# Optimal food delivery batching under varying demand

A reproducible undergraduate graph theory simulation. Ichiban is a **fictional**
depot on a fully synthetic road network; no external data, maps or APIs are used.
The authoritative supplied protocol is preserved as `IMPLEMENTATION_SPEC.md`.
The three studies are E1 (graph structure), E2 (travel/delay), and E3 (effective
batch-size limits). No ablations or sensitivity studies are included.

## Run on Windows / PowerShell

The delivered `.venv` is local to the current machine. To reproduce elsewhere:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt
.venv/Scripts/python.exe -m unittest discover -s tests -v
.venv/Scripts/python.exe -m src.experiments --pilot
.venv/Scripts/python.exe -m src.experiments
.venv/Scripts/python.exe -m src.visualize
.venv/Scripts/python.exe -m src.audit
.venv/Scripts/python.exe -m src.package
```

The run uses CPU only. Formal runs automatically execute correctness tests first;
pilot and formal outputs occupy separate directories. `--output <path>` can
choose an experiment destination; `src.visualize --results <path>` reads it.
The delivered final `src.audit` targets `results/` and audits the full protocol.
`src.package` creates a SHA-256 manifest and a ZIP containing code, inputs,
results, plots, checkpoints and candidate caches, excluding the local environment.
`--skip-tests` is an engineering override, recorded in metadata; it was not used
for the delivered pilot or formal run. To repeat all computation without using
checkpoints, choose a new experiment output directory. No results are fabricated
when a solve fails: status, gaps and missing effective limits remain explicit.

Exact dependency versions, including transitive packages, are pinned in
`requirements.txt`; Python and principal package versions are also recorded in
`results/run_metadata.json`. No GPU or optional pandas dependency is required.

## Read the result

- `docs/results_summary.md`: numerical E1/E2/E3 findings, variability and limits.
- `docs/theory.md`: English proofs of T1–T4 and the matching reduction.
- `results/figures/`: nine English-labeled figures, each PNG and SVG.
- `results/summary_tables.csv`: means, sample SD, valid counts and missing counts.
- `results/audit.json`: independent saved-data audit.

## Implementation and exactness

Road nodes are lexicographic `(x,y)`; for each node, right then up edges receive
independent `default_rng(332)` lengths in [0.4,0.6] km. Minutes = 2 × length.
Orders have zero-based IDs and locations sampled with replacement from the
lexicographic non-depot pool using a separate generator per seed. Draw 40 once;
use ID prefixes at n=10,20,30,40. There are 30 independent paired seed blocks.

`network.py` constructs the map and runs Dijkstra. `batching.py` builds the
feasibility graph, enumerates **all** cliques up to size four without exploring
larger clique extensions, and evaluates every permutation of every candidate.
Vectorized chunks accelerate permutation evaluation without changing the model.
The separate scalar evaluator supports independent correctness checks.

`optimize.py` chooses analytical singletons at k=1, maximum-weight **savings**
matching at k=2 (`maxcardinality=False`), and sparse set-partitioning ILPs at
k=3,4. ILPs request `mip_rel_gap=0.0` and a 60-second limit per problem. Only
status 0 with reported gap at most 1e-10 is called solver-certified, within numerical
tolerances. Exact matching is cross-checked against ILP and exhaustive partitions
on small instances. The E1 maximum-cardinality matching is a different metric.

Routes minimize combined travel plus lambda times total extra delay, with exact
floating ties broken by delay then route-ID order. Global partition ties are not
given a secondary objective; reported C,D refer to the selected optimum. Candidate
ordering is deterministic, but tied solutions can differ across solver versions.
Only J is guaranteed nonincreasing as the permitted limit increases.

All trip routes start/end at the depot, and all depart at time zero. There is no
finite fleet scheduling constraint. Trip count is not rider count. Extra delay
is relative to a direct one-way delivery, not total delivery time. All metrics
use minutes; J is a weighted time objective, not money. The cap is permitted,
never forced. Effective limit is relative only to the tested k=4 optimum.

## Data and restartability

`results/road_edges.csv` and `orders.csv` retain the actual input draws.
`road_shortest_times_min.npy` uses lexicographic road-node order.
`graph_metrics.csv` has 120 rows; exact clique numbers use NetworkX's exact
maximum-weight-clique branch-and-bound with unit vertex weights.
`optimization_metrics.csv` has 480 rows, including explicit solver statuses,
relative MIP gaps and dual bounds. `selected_batches.jsonl` stores chosen batch
IDs, visit orders, arrivals and delays **in route order**, travel and costs.
`effective_batch_size.csv` has 120 rows. `paired_demand_changes.csv` preserves
the 30 endpoint paired changes. Percentage savings are computed per seed first.

Each completed seed writes an atomic checkpoint. Gzip pickle candidate caches
permit restart without route reevaluation (only load these trusted local caches).
The config fingerprint prevents mixing settings. A partial run writes completed
rows without pretending to be complete; final metadata records counts and all
uncertified configurations. Pilot results are separate in `pilot_results/`.
The preselected illustrative instance is seed 0, n=10, independent of outcomes.
Plots use saved inputs/results and actual shortest paths; overlapping roads and
return legs can hide each other visually.

## Tests and final audit

Tests cover all specified hand examples, distances/units/repeatability,
duplicates, exact route tie breaking, all subsets vs clique-screened candidates,
fresh vs cached prefixes, exhaustive partitions vs ILP, weighted matching vs ILP,
weight vs cardinality, singletons and timeout labeling. Every formal solution is
validated from its routes. `src.audit` reloads saved edges, regenerates inputs,
recomputes graph metrics and every selected route, independently reoptimizes each
selected batch with the scalar evaluator, reconciles primal/dual objectives,
and checks monotonicity, effective limits and completion counts.

## Limits

One fixed synthetic map/depot, uniform demand, no queue/fleet restrictions,
constant speed, simultaneous orders, return-to-depot routes, fixed lambda=1,
delta=10 minutes, tolerance=2%, and maximum tested cap four. Results do not
describe the real Ichiban restaurant, Williamsburg, or measured peak-hour demand.

An initial test failed because it used exact floating equality at a ~1e-15
difference; it was corrected before experiments, without model changes.
