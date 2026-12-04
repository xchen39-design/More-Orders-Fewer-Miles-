<div align="center">

![Food delivery research banner](assets/hero.svg)

# Optimal Food Delivery Batching

**How does demand change the value of combining deliveries?**

![Python](https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Graph Theory](https://img.shields.io/badge/Graph_Theory-NetworkX-21C7A8?style=for-the-badge)
![Optimization](https://img.shields.io/badge/Optimization-Matching_%2B_ILP-F5A65B?style=for-the-badge)
![Study](https://img.shields.io/badge/Study-Synthetic_Simulation-8B8CF8?style=for-the-badge)

[Findings](#key-findings) · [Method](#from-road-network-to-optimal-batches) · [Reproduce](#reproduce-the-study) · [Research notes](docs/results_summary.md)

</div>

> An undergraduate graph theory research project for MATH 332. All roads and orders are synthetic; “Ichiban” is a fictional depot. No external maps, customer data, or APIs are used.

## The research question

Combining food deliveries can reduce courier travel, but detours can delay customers. This project asks how increasing demand changes the compatibility graph, the travel–delay tradeoff, and the smallest batch limit that stays near the best tested objective.

| Experimental scope | Value |
| :--- | :--- |
| Road network | 11 × 11 grid · 121 nodes · 220 weighted edges |
| Demand levels | 10, 20, 30, 40 orders |
| Maximum permitted batch sizes | 1, 2, 3, 4 |
| Replication | 30 independent seed blocks; paired demand prefixes |
| Saved formal evaluations | 120 graphs · 480 optimization solutions |

## Key findings

<table>
<tr><th>62.2%</th><th>58.6%</th><th>480 / 480</th></tr>
<tr><td>Mean objective savings<br/>40 orders, cap 4</td><td>Mean objective savings<br/>30 orders, cap 4</td><td>Exact or solver-certified<br/>in the supplied audit</td></tr>
</table>

Savings compare with singleton delivery and are computed per seed before averaging. Solver certificates are subject to numerical tolerances. These are findings from the supplied simulation outputs, not measured operational savings.

### E1 · More demand, more compatible partners

Mean degree rises from **8.27 to 36.25** as demand rises from 10 to 40 orders, while mean edge density stays around **0.92–0.93**. A larger partner pool does not require a large increase in density.

![Graph structure across demand levels](results/figures/03_E1_graph_structure.png)

### E2 · Travel savings come with additional delay

At **30 orders**, larger permitted batches reduce the combined objective, with diminishing incremental gains.

| Batch cap | Travel / order | Extra delay / order | Objective / order | Objective savings |
| :---: | ---: | ---: | ---: | ---: |
| 1 | 10.855 min | 0.000 min | 10.855 min | — |
| 2 | 6.269 min | 0.124 min | 6.393 min | 41.1% |
| 3 | 4.781 min | 0.231 min | 5.012 min | 53.8% |
| 4 | 4.096 min | 0.390 min | 4.486 min | 58.6% |

Table values are means over 30 seed blocks. See the [full results](docs/results_summary.md) for sample standard deviations.

![Travel, delay and combined objective](results/figures/05_E2_travel_delay_objective.png)

### E3 · Higher demand makes larger batch limits more valuable

At 10 orders, cap 3 is within 2% of cap 4 in **16/30** instances. At 30 and 40 orders, every instance requires cap 4 to meet this criterion. “Near-optimal” means relative to the **best tested cap of four**.

![Effective batch limit distribution](results/figures/08_E3_effective_limit_distribution.png)

## From road network to optimal batches

```mermaid
flowchart LR
    A[Weighted synthetic roads] --> B[Dijkstra shortest paths]
    B --> C[Order compatibility graph]
    C --> D[Enumerate cliques up to size 4]
    D --> E[Check every visit permutation]
    E --> F[Optimize disjoint batches]
    F --> G[Travel, delay and effective limits]
```

A clique is a **screening condition**, not a guarantee that a feasible multi-order route exists. Every candidate is checked against the delivery-delay constraint.

The model minimizes travel plus weighted total extra delay, normalized by the number of orders:

$$J = (C_{\mathrm{total}} + \lambda D_{\mathrm{total}})/n, \qquad \lambda=1.$$

Extra delay is measured against direct one-way delivery; every trip starts and ends at the depot. Each customer's extra delay must be at most **10 minutes**.

| Permitted cap | Optimization method |
| :---: | :--- |
| 1 | Analytical singleton solution |
| 2 | Maximum-weight savings matching |
| 3–4 | Set-partitioning integer linear program via SciPy / HiGHS |

Only the combined objective is guaranteed to be nonincreasing as the cap grows. Travel and delay separately describe the selected optimum. The [theory notes](docs/theory.md) explain the graph results and matching reduction.

<details>
<summary><strong>See an example of actual shortest-path delivery routes</strong></summary>

![Example delivery routes](results/figures/09_example_actual_shortest_routes.png)

The illustrative instance is preselected: seed 0, 10 orders. Overlapping roads and return legs can obscure one another.

</details>

## Reproduce the study

From the repository root, create an environment and install the supplied pinned dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

On Windows PowerShell, create the environment with `python -m venv .venv` and activate it with `.venv\Scripts\Activate.ps1`.

```bash
# Small pilot, then the formal experiment
python -m src.experiments --pilot
python -m src.experiments

# Rebuild figures and independently audit saved results
python -m src.visualize
python -m src.audit
```

The supplied run records Python 3.13.7. Exact package pins are in [requirements.txt](requirements.txt). Existing checkpoints resume completed seeds; use `python -m src.experiments --output results_fresh` for fresh computation. Then run `python -m src.visualize --results results_fresh` to plot that directory. The audit command targets `results/`.

**No execution is needed to explore the findings:** figures, result tables, selected routes, metadata, and the supplied audit are already included. See [detailed reproduction and implementation notes](docs/reproduction.md).

## Explore the repository

```text
├── assets/                    README artwork
├── config.json                Fixed study configuration
├── src/                       Network, routes, optimization, experiments, audit
├── tests/                     Model and optimization correctness checks
├── docs/
│   ├── theory.md              Proofs and matching reduction
│   ├── results_summary.md     E1–E3 tables, variation and limitations
│   └── reproduction.md        Original detailed implementation notes
├── results/
│   ├── figures/               9 figures, each PNG + SVG
│   ├── *.csv                  Inputs, metrics and summary tables
│   ├── selected_batches.jsonl Selected routes and delivery details
│   ├── audit.json             Supplied independent audit record
│   ├── checkpoints/           Per-seed restart records
│   └── cache/                 Candidate caches for restarting
├── pilot_results/             Separate pilot outputs
└── IMPLEMENTATION_SPEC.md      Original research protocol
```

Start with the [numerical summary](docs/results_summary.md), inspect the [summary tables](results/summary_tables.csv), or examine the [saved audit](results/audit.json). Candidate caches use pickle and should only be loaded from trusted sources.

## Scope and limitations

This is a static simulation on one fixed map with uniform demand, constant speed, simultaneous departures and return-to-depot trips. It has no congestion, service times, finite fleet, queueing or dynamic dispatch. Trip count is not rider count, and the objective is weighted time rather than money.

The conclusions depend on the fixed delay cap, delay weight, 2% tolerance and maximum tested batch cap. They do not describe a real restaurant or observed city demand. Demand levels share prefixes within each seed; the study has **30 independent paired blocks**, not 120 independent replicates.

## Validation and provenance

The supplied audit reports **480 exact/certified solutions**, **6,507 selected batches recomputed**, and **360 monotonicity inequalities checked**. These are archived execution results; they are distinct from any checks run while preparing this repository.

The original source code and experimental outputs are preserved. Presentation changes are described in [repository preparation notes](docs/repository_preparation.md). File hashes for this edition are recorded in [manifest_sha256.json](manifest_sha256.json).
