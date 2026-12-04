# MATH 332 — Research & Implementation Specification

**Project:** Optimal Food Delivery Batching Under Varying Demand: A Graph-Theoretic Simulation  
**For:** Codex implementation  
**Scope:** Single-depot synthetic road network; E1, E2, E3 only. No ablation, no real map, no external data required.

## 0. Instructions to Codex

Build a small, reproducible Python research project according to this specification. The project is for an undergraduate graph theory course, not an industrial delivery system. Prioritize mathematical correctness, transparent code, and one defensible research finding over features or speed. Do not invent results or silently modify experimental parameters. Explain the design and validation of each stage. Use an existing project directory if one is provided; otherwise create a new folder. Keep source files, raw experimental results, figures, and a short results summary. Run the validation tests before the formal experiments. If computation or dependencies block execution, report the actual blocker and preserve the completed work; do not substitute heuristic output for certified optima without labeling it.

The restaurant is named **Ichiban** purely as a fictional depot label. Its location, roads, customers and orders are entirely simulated. This is not an empirical case study of the real restaurant or Williamsburg. Do not download OpenStreetMap data or introduce OSMnx, geocoding, external APIs, multiple restaurants, traffic simulation, dynamic dispatch, or additional experimental studies.

## 1. Research question and hypotheses

**Research question:** How does increasing the number of orders in a fixed delivery region affect the benefits of larger delivery batches and the smallest near-optimal batch-size limit?

- H1: With more orders, each order has more potential batching partners on average.
- H2: Increasing the permitted batch-size limit cannot worsen the exact optimal combined objective; resource savings and customer delay may exhibit a trade-off, and marginal benefits may diminish.
- H3: Higher order demand may make larger batches more valuable. This is an empirical hypothesis, not an assumed result.

Research logic: demand → compatibility graph structure → feasible batches → delivery-cost/delay trade-off → effective batch-size limit. The experiment may instead find that small batches are sufficient at every demand level. Report whichever outcome is supported by the results.

## 2. Fixed simulation parameters

| Parameter | Value |
|---|---|
| Road network | Undirected weighted 11 × 11 square grid |
| Nominal area | 5 × 5 km; nominal node spacing 0.5 km |
| Road edges | Horizontal/vertical nearest-neighbor edges only (121 vertices, 220 edges) |
| Simulated edge lengths | Independent uniform draws in [0.4, 0.6] km, one fixed map |
| Road seed | 332 |
| Restaurant | Ichiban, at grid node (5, 5) |
| Customer pool | All 120 non-depot nodes |
| Order location distribution | Uniform, independent draws with replacement from the pool |
| Vehicle speed | 30 km/h, constant |
| Demand levels n | 10, 20, 30, 40 simultaneously ready orders |
| Maximum batch size k | 1, 2, 3, 4 |
| Per-order extra delay limit delta | 10 minutes |
| Delay penalty lambda | 1 |
| Independent order seeds | 0 through 29 |
| Near-optimal tolerance | 2% relative to the k=4 objective |
| Trip start/end | Every batch starts at and returns to the depot |
| Time model | All orders ready at time zero; no loading/service time, congestion, or queue |

The 5 × 5 km square replaces the previously discussed real-map radius. The plotted grid uses nominal coordinates; the sampled edge lengths are effective simulated road lengths, not measured Euclidean distances. Use a single fixed road network for all runs, so order demand is the main manipulated variable. The term “peak demand” means many simultaneously ready orders, not measured real-world hourly demand. The resource cost is aggregate courier travel time, not the actual minimum number of riders or customer queueing time.

Use a separate random generator for road lengths and for orders (`numpy.random.default_rng`). Construct nodes and edges in deterministic order (e.g. lexicographic nodes; add right and up neighbors). Save the actual road edge weights and generated orders, rather than relying on seeds alone. For each order seed draw 40 customer locations once; use the first n for each demand level. Give orders distinct IDs even if their locations coincide. This creates 30 independent blocks of paired demand scenarios (120 instances in total); do not treat all 120 as independent when analyzing cross-demand differences.

## 3. Mathematical model

### 3.1 Road graph and delivery graph

Let G_R = (V_R, E_R, w) be the undirected road graph. Edge length ℓ(e) is in km. Convert to travel minutes using w(e) = 60ℓ(e)/30 = 2ℓ(e). Precompute the shortest-travel-time matrix d(u,v) with Dijkstra's algorithm (NetworkX is sufficient). It must be symmetric, finite, nonnegative, and satisfy the triangle inequality.

Let r denote the depot and v_i the road node of order i. The complete weighted delivery graph has the depot and all order IDs as vertices; its weights are d(v_i,v_j). Distinct orders may share a location, so some inter-order distances may be zero. Direct delivery time is b_i = d(r,v_i).

### 3.2 Route evaluation

A batch B is a nonempty subset of order IDs with |B| ≤ k. A route π is a permutation (i_1,...,i_m) of B. All batches depart at time zero for the purpose of calculating delivery delays; there is no finite fleet scheduling constraint.

- Arrival at i_1: t_{i_1}(π) = d(r,v_{i_1}).
- Arrival at i_j: t_{i_j}(π) = d(r,v_{i_1}) + Σ_{h=1}^{j-1} d(v_{i_h},v_{i_{h+1}}).
- Extra delay: D_i(π) = t_i(π) − b_i.
- Round-trip courier travel time: L(π) = t_{i_m}(π) + d(v_{i_m},r).
- Feasible route: D_i(π) ≤ δ for every order in B.
- Route cost: q(π) = L(π) + λ Σ_{i∈B} D_i(π).

For each batch B, enumerate all |B|! permutations (at most 24). Retain the feasible permutation with minimum q(π), not necessarily minimum distance. Break route-level ties by lower total extra delay, then lexicographic order IDs. Save its route, L, individual delays, total delay, and cost q_B. If no feasible permutation exists, reject B. Singleton batches are always feasible and have zero extra delay. Numerical tolerance: 1e-8 minutes for feasibility comparisons; clamp only tiny negative delays caused by floating-point noise.

### 3.3 Order compatibility graph

Construct a simple undirected graph G_C on order IDs. Insert edge ij if at least one of the two order sequences (i,j) or (j,i) is feasible under the delay limit. Specifically, for sequence (i,j), the first order has zero extra delay and the second has delay

D_j = d(r,v_i) + d(v_i,v_j) − d(r,v_j).

Evaluate the reverse sequence too. Do not define an edge merely by customer proximity or positive cost savings. Feasibility and economic benefit are distinct.

Any feasible multi-order batch induces a clique in G_C, but the converse does not hold in general. Enumerate cliques of sizes 1 through 4 (not only maximal cliques). Validate every candidate by the route evaluator above. Use an enumeration bounded at size 4, e.g. sorted neighbor intersections; do not enumerate all large cliques just to filter them afterward. The maximum clique number for E1 is a separate graph statistic and is not restricted to size 4.

### 3.4 Global optimization

Let ℬ_k be the collection of feasible batches with size at most k, each with its stored optimal route. Introduce binary variable x_B for every B ∈ ℬ_k.

Minimize Σ_{B∈ℬ_k} q_B x_B,

subject to Σ_{B∈ℬ_k: i∈B} x_B = 1 for every order i, and x_B ∈ {0,1}.

This is a set partitioning integer linear program. Build a sparse incidence matrix and solve using `scipy.optimize.milp` (HiGHS). The objective is aggregate cost; divide by n for the reported per-order metric. Always recompute final cost and feasibility from the selected routes, and report solver status, gap and solve time. A finite time limit is acceptable (initially 60 s per ILP; configurable); do not claim optimality for a timeout or uncertified incumbent. Request zero relative MIP gap if supported, and label optimality as solver-certified within numerical tolerances. For k=1, solve directly with all singleton batches.

For k=2, also implement maximum-weight matching as an exact specialized method. Let q_i = 2d(r,v_i), and weight of a compatible pair ij be s_ij = q_i + q_j − q_{ij}. Maximize the sum of savings over a matching, with unmatched orders served singly. Use `maxcardinality=False`, exclude negative savings (zero savings can be omitted), and verify the objective against the k=2 ILP in small test instances. The maximum-cardinality matching used in E1 is a different metric. When k=3 or 4 use the ILP. Do not substitute maximum-cardinality matching for maximum-weight matching.

Global partition ties may produce different C and D with equal J. Keep deterministic candidate ordering and report C and D for the selected optimum; no uniqueness or monotonicity of either component is assumed. If ties matter materially, disclose them rather than claiming that the chosen partition is uniquely optimal.

### 3.5 Evaluation metrics

For chosen partition P and each batch's chosen route:

- C = (Σ_{B∈P} L_B) / n: mean courier travel minutes per order, including return trips.
- D = (Σ_i D_i) / n: mean extra customer delay (minutes).
- J = C + λD: combined per-order cost.
- J_k*: certified optimal J at batch-size limit k.
- B_count = |P|: number of delivery trips, not number of simultaneously required drivers.
- Average actual batch size = n / |P|.
- Max extra delay = max_i D_i.
- Relative objective improvement over singleton baseline = (J_1* − J_k*) / J_1*.
- Marginal benefit of increasing limit to k = J_{k−1}* − J_k*.
- Effective batch-size limit k_eff = min{k ∈ {1,2,3,4}: J_k* ≤ 1.02 J_4*}.

The last quantity is the smallest permitted maximum batch size that reaches within 2% of the best objective tested, not the actual average size of batches and not a guarantee of optimality among sizes above 4. Calculate it per order instance first. Only calculate exact k_eff when the required objectives are certified; flag missing or uncertain values rather than filling them with guesses. C and D use minutes, λ is dimensionless, and J is a weighted time metric, not monetary cost.

## 4. Theory to support the report

Include an English proof or proof sketch of each statement in `docs/theory.md`. These are model properties, not claims of new general graph theory theorems.

**T1: Expected average degree.** If locations are IID, and the compatibility rule and map are fixed, let p be the probability that two independently sampled orders are compatible. For each pair, the edge indicator has expectation p; by linearity E[|E|] = n(n−1)p/2. The handshaking lemma gives E[average degree] = (n−1)p, and expected edge density equals p. Pairwise independence of edge indicators is not required. This explains increased absolute opportunities, not necessarily increased edge density.

**T2: Pair-batching minimum trip count.** When the limit is two, every feasible partition corresponds to a matching M plus singleton orders. The number of trips is n−|M|, so its minimum is n−ν(G_C), with ν the maximum-cardinality matching size. This is a trip-count optimum, not necessarily the optimum of J. For J, prove separately the maximum-weight matching reduction by subtracting the savings of selected disjoint pairs from the all-singleton cost.

**T3: Clique necessity.** If a route is feasible, removing stops not in a given subset and shortcutting via shortest paths cannot increase the arrival times of retained orders by the triangle inequality. Their direct baselines are unchanged. Every retained pair is therefore feasible in its inherited order, so the original batch induces a clique. The converse fails in general: on a star with three leaves at travel time 5 minutes from the depot, δ=10, every pair is feasible (extra delays 0 and 10), but three leaves require the last customer to have extra delay 20. Thus clique screening must be followed by route validation.

**T4: Objective monotonicity.** The feasible partitions for k are a subset of those for k+1. Therefore J_1* ≥ J_2* ≥ J_3* ≥ J_4*. Neither diminishing marginal returns nor separate monotonic trends in C and D follow from this theorem; evaluate them empirically.

## 5. Main experiments — only E1, E2, E3

One shared experiment matrix: 30 order seeds × 4 demand levels × 4 limits = 480 solution evaluations. This includes analytical singleton and matching solutions; it does not mean 480 ILP calls. E1 uses the 120 compatibility graphs, E2 uses the n=30 slice, E3 uses the full matrix. Do not add ablation or extra sensitivity experiments. For efficiency, within each seed build the n=40 graph and feasible batches once and filter by order IDs for smaller n and by size for smaller k. This is valid because all feasibility and route costs depend only on the batch and fixed map, not on the other orders. Save intermediate data for restartability. An independent n-specific construction on a small fixture should verify this caching assumption.

### E1 — Demand vs. Graph Structure

**Question:** Does greater demand create more potential batching opportunities?

For each seed and n, record edge count, mean degree 2|E|/n, edge density 2|E|/[n(n−1)], maximum-cardinality matching ratio 2ν(G_C)/n, exact clique number ω(G_C), isolated-vertex fraction, and optionally the number of feasible groups by size 1–4 (derived, not a new experiment). Compute the exact clique number with a suitable exact algorithm; if it cannot be certified, label it accordingly or omit that metric with explanation.

Plot mean degree vs n and other graph metrics vs n. For the theoretical degree comparison, estimate p as the pooled edge density at n=40 across the same seeds and plot (n−1)p; label it a model prediction with p estimated from the simulated data, not an independent validation. Report edge density separately to distinguish average degree from density. Use fraction or percentage, clearly labeled.

### E2 — Efficiency–Delay Trade-off

**Question:** How much travel time is saved by allowing larger batches, and what extra customer delay accompanies these choices?

Use n=30 and the same 30 seeds for k=1,2,3,4. Compare C, D, J, total trip count, actual average batch size, and max delay. Report the percentage objective and travel-cost savings relative to k=1 and the incremental objective gains. Plot C and D in separate aligned panels or figures with minutes on the axes; J vs k; and optionally trip count vs k. Report mean ± SD (or explicitly labeled confidence intervals), and calculate baseline savings per seed before averaging. Do not assert that C always falls or D always rises with k: only optimal J is mathematically nonincreasing. Do not confuse an allowed limit with a forced batch size.

### E3 — Demand-dependent effective batching

**Question:** Does demand affect the marginal value of allowing larger delivery batches and the near-optimal batch-size limit?

Use all n and k combinations. Plot relative J improvements vs k, one curve per demand level, and plot or tabulate ΔJ_2, ΔJ_3, ΔJ_4 by demand. Compute k_eff for each seed and report the distribution P(k_eff=j) for j=1,2,3,4, optionally the mean/median. A stacked distribution plot or grouped bars is preferred over only plotting a rounded mean. A useful practical statistic is the fraction of instances in which allowing at most two orders achieves within 2% of the k=4 optimum. Report paired changes across demand levels where useful (same order seed). The primary outcome is the demand-dependence of near-optimal limits and marginal benefits, regardless of whether H3 is supported. If all demand levels exhibit a similar limit, that is a legitimate negative result under the assumptions.

## 6. Implementation structure (suggested)

```text
food_delivery_graph_project/
  README.md
  requirements.txt
  config.json
  src/
    network.py          # grid, lengths, shortest path matrix
    orders.py           # seeded order generation
    batching.py         # compatibility, clique enumeration, route evaluation
    optimize.py        # singleton, maximum-weight matching, ILP
    experiments.py     # shared matrix, metrics, checkpointing
    visualize.py       # figures from saved results
  tests/
    test_model.py
    test_optimization.py
  docs/
    theory.md
    results_summary.md
  results/
    road_edges.csv
    orders.csv
    graph_metrics.csv
    optimization_metrics.csv
    selected_batches.jsonl
    effective_batch_size.csv
    summary_tables.csv
    run_metadata.json
    figures/
```

Suggested libraries: Python 3, NumPy, NetworkX, SciPy (with `milp`), Matplotlib; pandas is optional. Use a virtual environment and record exact package versions from a successful run. No internet or API is required for data. Document runnable commands (e.g. `python -m src.experiments --pilot`, `python -m src.experiments`, `python -m src.visualize`, `python -m unittest discover -s tests`). CLI names may change if README matches the implementation. Do not require a GPU. Use vectorization, cached batches, sparse constraints, or checkpoints if useful, without altering the model.

## 7. Validation and acceptance criteria

Before full experiments, complete a small hand-checkable fixture and a short pilot (e.g. seeds 0 and 1, n=10 and 20). The pilot is an engineering correctness check, not a fourth research experiment. Do not tune parameters to obtain a preferred research trend. If a parameter must change for a genuine model/feasibility reason, describe the issue and proposed change for review before the formal run; do not mix regimes in the final dataset.

Minimum automated checks:

1. Road graph has 121 nodes, 220 edges, all nodes connected, correct edge units and symmetric shortest paths; triangle inequality holds within tolerance. Verify same seed regenerates identical data.
2. Singleton: D=0, L=2d(r,v_i), J=L for n=1. Duplicate customer locations still correspond to distinct orders.
3. Pair example: on a path with depot r, order A at 4 min from r and B another 3 min beyond A, route r→A→B→r has L=14, delays (0,0), separate round trips cost 22. Reverse route has delays (6,0) indexed as (A,B); with δ=5 reverse is infeasible but the pair is compatible.
4. Star counterexample in T3: all pairs feasible, triple infeasible; graph contains K3 but route validation excludes that triple.
5. For small n (e.g. 4–8), compare clique-screened candidates against exhaustive subsets and route checks. Confirm no feasible batch is omitted. Test cached subset results against fresh enumeration.
6. For small n, independently enumerate all feasible partitions and compare exact optimal cost against ILP; also compare k=2 matching to ILP. Include a negative-savings or synthetic weighted-matching test so matching is not forced to maximize cardinality.
7. Every selected solution covers every order exactly once, respects k, has valid route permutations and per-order extra delay ≤ δ, and reconciles stored objective with recomputed route costs.
8. For certified results J is nonincreasing in k (tolerance 1e-7 per order); k=1 has D=0 and B_count=n; E1 ratios in [0,1]; no infeasible or timed-out solve is labeled optimal. For incomplete runs mark missing values and counts.
9. Confirm 120 graph rows and 480 solution evaluation rows, including explicit status for unsuccessful runs; 120 k_eff rows or explicit missing statuses. If not complete, report exact counts, failed seeds/configs and why.

## 8. Output files and figures

Raw data requirements:
- `road_edges.csv`: road endpoints, length_km, travel_min, and nominal coordinates if useful.
- `orders.csv`: seed, order_id, grid node; the 40-order draw per seed is enough, smaller instances use prefixes.
- `graph_metrics.csv`: seed, n, all E1 statistics, and optional feasible-batch counts by size.
- `optimization_metrics.csv`: seed, n, k, method, status, MIP gap if applicable, C, D, J, travel totals, trip count, average actual batch size, max delay, baseline improvement, candidate count, solve time.
- `selected_batches.jsonl`: seed/n/k, each batch's order IDs, visit sequence, arrival and delay values, trip length/time and cost. Record actual selected routes; no fabricated assignments.
- `effective_batch_size.csv`: seed, n, k_eff, J4, status, and optionally the per-limit objective values.
- `summary_tables.csv`: aggregation level, metric, mean, SD, count; report denominators and missingness.
- `run_metadata.json`: configuration, seeds, package versions, solver options, test summary, and any deviations.

Produce publication-readable English-labeled plots (PNG and preferably SVG or PDF):
1. Synthetic road grid, Ichiban, and example order locations.
2. Compatibility graphs for low/high demand using the same order seed.
3. E1 graph structure metrics vs demand (split into readable panels/files).
4. E2 C/D/J vs permitted batch size, with variability shown.
5. E3 relative objective improvements, marginal gains, and effective-limit distribution.
6. Illustrative singleton vs optimized routes on the same synthetic network (draw actual shortest paths, label order/depot and explain overlap). Pick a predetermined example seed, e.g. 0, n=10 or n=20, rather than cherry-picking a visually favorable outcome.

Use saved raw data to generate figures. Clearly label synthetic network and simulated orders. Do not create charts populated with assumed results. If a PDF figure is produced, it is just an optional plot export, not a request to generate a report PDF.

## 9. Results summary and handoff

Write `docs/results_summary.md` after execution. Include:
- Commands run, dependency versions, validation outcomes and completion counts.
- E1: how degree, density and matching opportunities change; connect to T1 and T2.
- E2: actual travel savings, extra delay, and objective gains; distinguish a mathematical guarantee from observations.
- E3: actual effective-limit distributions and marginal gains; state whether H3 is supported, contradicted or inconclusive.
- One concise main finding with real numbers, variability and limits of interpretation. Do not force a positive finding.
- Limitations: one fixed synthetic map and depot, uniform demand, all orders ready simultaneously, constant vehicle speed, no queueing or fleet limits, return-to-depot assumption, chosen λ/δ/2% tolerance and cap of four. The result is conditional on these settings and is not a claim about Ichiban, Williamsburg or real peak-hour operations.
- Any deviations, solver failures, numerical gaps, or unavailable output; do not hide them.

Final deliverable to the user: source code, reproducible config, tests, raw results, summary tables, figures and the short Markdown results summary. No need to write the full course report at this stage. The user will review the model and the empirical findings before writing the report.

## 10. Execution order

1. Implement road graph and order generation; validate data.
2. Implement route evaluator and compatibility graph; validate with hand examples.
3. Implement clique screening, matching and ILP; cross-check on small instances.
4. Run pilot and report issues; proceed with fixed protocol if tests pass.
5. Run the full experiment matrix and checkpoint outputs.
6. Generate figures and results summary from real outputs. Stop with the completed handoff; no extra experiments.
