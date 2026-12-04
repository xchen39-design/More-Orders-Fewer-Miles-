# Results summary

## Material Passport
Type: synthetic code experiment; status: executed. Sources: saved outputs in results/.
Protocol: IMPLEMENTATION_SPEC.md; no external data; E1, E2, E3 only.

## Execution and validation
Python 3.13.7; packages: numpy 2.5.5, scipy 1.18.1, networkx 3.7, matplotlib 3.11.2.
Commands (from project root, using .venv/Scripts/python.exe on Windows):
```text
python -m unittest discover -s tests -v
python -m src.experiments --pilot
python -m src.experiments
python -m src.visualize
python -m src.audit
```
All 9 pre-run tests passed: network metric/units/repeatability, order prefixes and duplicates,
hand path, star counterexample, exhaustive candidates and fresh-prefix caching, exhaustive
partitions vs ILP and pair matching, non-cardinality weighted matching, singleton and timeout labeling.
Pilot: seeds 0,1; n=10,20; 16/16 exact or solver-certified evaluations; no protocol changes.
Formal run: 120 graphs, 480 solution evaluations, 480 exact/certified solutions, 120 effective-limit rows.
Singleton and pair solutions use exact analytical/matching methods; k=3,4 use HiGHS
with zero requested MIP relative gap. Solver certification is within numerical tolerances.
Mean ± sample SD uses 30 independent order-seed blocks at each setting. Demand levels are
paired prefixes within a block, not 120 independent replicates. Percentage savings are
computed within each seed before aggregation. Descriptive results; no hypothesis-test p-values.

## E1: demand and graph structure
| Orders n | Mean degree | Edge density | Matching coverage | Exact clique number | Isolated fraction |
|---|---|---|---|---|---|
| 10 | 8.267 ± 0.542 | 0.919 ± 0.060 | 1.000 ± 0.000 | 8.467 ± 0.860 | 0.000 ± 0.000 |
| 20 | 17.480 ± 0.663 | 0.920 ± 0.035 | 1.000 ± 0.000 | 16.067 ± 1.202 | 0.000 ± 0.000 |
| 30 | 26.811 ± 0.803 | 0.925 ± 0.028 | 1.000 ± 0.000 | 23.900 ± 1.626 | 0.000 ± 0.000 |
| 40 | 36.250 ± 0.832 | 0.929 ± 0.021 | 1.000 ± 0.000 | 31.800 ± 2.024 | 0.000 ± 0.000 |
Pooled n=40 edge density estimates p=0.929487; the plotted degree prediction is (n−1)p.
This uses the same simulation data and is a model comparison, not independent validation.
T1 explains why the absolute number of possible partners increases without a required
increase in edge density. T2 converts maximum-cardinality matching into the minimum
trip count for pair-only batching; that is a separate objective from J.

## E2: travel and customer delay at n=30
| Limit k | C (min/order) | D (min/order) | J (min/order) | Trips | Actual batch size | Max extra delay (min) |
|---|---|---|---|---|---|---|
| 1 | 10.855 ± 0.733 | 0.000 ± 0.000 | 10.855 ± 0.733 | 30.000 ± 0.000 | 1.000 ± 0.000 | 0.000 ± 0.000 |
| 2 | 6.269 ± 0.381 | 0.124 ± 0.056 | 6.393 ± 0.395 | 15.133 ± 0.346 | 1.983 ± 0.043 | 1.785 ± 0.912 |
| 3 | 4.781 ± 0.268 | 0.231 ± 0.108 | 5.012 ± 0.258 | 10.633 ± 0.556 | 2.829 ± 0.148 | 2.339 ± 1.088 |
| 4 | 4.096 ± 0.239 | 0.390 ± 0.158 | 4.486 ± 0.253 | 8.467 ± 0.571 | 3.558 ± 0.231 | 3.437 ± 1.314 |

| Limit k | Objective savings (%) | Travel savings (%) | Incremental J gain (min/order) |
|---|---|---|---|
| 1 | 0.000 ± 0.000 | 0.000 ± 0.000 | — |
| 2 | 41.073 ± 1.143 | 42.216 ± 0.919 | 4.462 ± 0.372 |
| 3 | 53.758 ± 1.478 | 55.907 ± 1.227 | 1.381 ± 0.187 |
| 4 | 58.605 ± 1.858 | 62.202 ± 1.779 | 0.526 ± 0.146 |
Only J monotonicity is guaranteed by T4; C and D are selected-optimum component values.
No uniqueness of global partitions or separate monotonicity is claimed. Routes are
selected by minimum combined cost, then total delay, then lexicographic IDs.

## E3: demand-dependent near-optimal limits
| Orders n | k_eff=1 | k_eff=2 | k_eff=3 | k_eff=4 | Pair limit within 2% | J savings at k=4 (%) |
|---|---|---|---|---|---|---|
| 10 | 0/30 (0.0%) | 0/30 (0.0%) | 16/30 (53.3%) | 14/30 (46.7%) | 0/30 | 40.717 ± 5.837 |
| 20 | 0/30 (0.0%) | 0/30 (0.0%) | 1/30 (3.3%) | 29/30 (96.7%) | 0/30 | 53.606 ± 2.911 |
| 30 | 0/30 (0.0%) | 0/30 (0.0%) | 0/30 (0.0%) | 30/30 (100.0%) | 0/30 | 58.605 ± 1.858 |
| 40 | 0/30 (0.0%) | 0/30 (0.0%) | 0/30 (0.0%) | 30/30 (100.0%) | 0/30 | 62.165 ± 1.449 |

| Orders n | ΔJ2 | ΔJ3 | ΔJ4 (all min/order; mean ± SD) |
|---|---|---|---|
| 10 | 3.385 ± 0.804 | 0.765 ± 0.405 | 0.228 ± 0.293 |
| 20 | 4.159 ± 0.496 | 1.232 ± 0.196 | 0.421 ± 0.194 |
| 30 | 4.462 ± 0.372 | 1.381 ± 0.187 | 0.526 ± 0.146 |
| 40 | 4.581 ± 0.308 | 1.451 ± 0.131 | 0.625 ± 0.090 |
Paired n=40 minus n=10 change in relative k=4 savings: 21.448 ± 5.704 percentage points (N=30 blocks); positive in 30/30 blocks.
Paired change in the marginal benefit of k=4 over k=3: 0.397 ± 0.303 min/order; positive in 28/30 certified paired blocks.
Paired change in effective limit: 0.533 ± 0.507.
H3 is supported descriptively under this model; this is a conditional simulation result, not a claim about real demand.

## Main finding
On the fixed synthetic map, mean relative objective savings at k=4 rise from 40.717 ± 5.837% at n=10 to 62.165 ± 1.449% at n=40 (mean ± SD; 30 paired seed blocks). Mean k_eff is 3.467 and 4.000, respectively.
T1 explains the increasing pool of possible partners; the optimization then determines
which multi-order groups actually save combined travel and delay cost. The empirical
demand trend does not follow from T1 or T4 alone.

## Limitations and implementation issues
One fixed synthetic map and central fictional depot; uniform IID customer locations;
simultaneously ready orders; constant speed; no congestion, service times, queueing,
finite fleet, driver availability, or dynamic dispatch. Every trip returns to depot.
Travel C is aggregate courier time per order, not fleet size or customer waiting time.
The conclusions depend on lambda=1, delta=10 minutes, the 2% tolerance, and cap k=4.
k_eff is relative to the best tested cap, not an optimum over caps above four.
Nominal plotting coordinates are not measured road lengths. No claims concern the real
Ichiban restaurant, Williamsburg, or observed peak-hour operations.
Default Python lacked NetworkX; a local virtual environment was installed and pinned.
An initial singleton test compared floating values with exact equality and failed at
~1e-15; corrected to an assertion at 12 decimal places before pilot/formal execution. No model change.
Uncertified formal evaluations: 0. Details: [].
No additional research experiments or parameter tuning were performed. Global ties are
not exhaustively analyzed; reported C,D describe the stored selected optimum, not a unique one.

## Files
Raw CSVs, JSONL selected routes, exact edge weights, orders and shortest-time matrix:
`results/`. Atomic seed checkpoints and gzip candidate caches support restartability.
Figures: `results/figures/`, each PNG and SVG. Theory: `docs/theory.md`.
See `results/audit.json` for the independent saved-data audit and `manifest_sha256.json`
for the final file hashes.
