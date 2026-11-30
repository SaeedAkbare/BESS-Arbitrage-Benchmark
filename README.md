# BESS Arbitrage Benchmark

An installable Python research benchmark for battery arbitrage: physically feasible dynamic programming, binary MILP, independent dispatch validation, and chronological replay of real European electricity prices.

The repository combines a reproducible eight-day physical optimization benchmark with a **three-year commercial scenario evaluation (2022–2024; 1,096 delivery days)** using historical DE-LU day-ahead prices. It compares DP and MILP, pre-auction forecasts, transaction fees, economic wear provisions, capacity fade and financial downside risk. Results are simulated, not evidence of bankable trading returns.

## Three-year commercial results at a glance

![Three-year economic surplus by strategy, including the non-tradable daily oracle](docs/figures/strategy-surplus.svg)

**€743,805** simulated economic surplus for median forecast + MILP in the base scenario; **88.19%** final modelled state of health. See [commercial methodology, assumptions and full results](#commercial-extension-scenario-based).

## Reproduce

Python 3.12 is the recorded environment. From this repository:

```sh
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock.txt
python -m pip install --no-deps --no-build-isolation -e .
pytest -q
ruff check .
python examples/dispatch.py
bess evaluate
```

`bess evaluate` uses the committed historical snapshot and writes results locally. To retrieve it again, use `bess download`; this requires internet access and may encounter source rate limits. `bess study` independently runs the synthetic accuracy/scaling benchmark. Direct dependencies and the complete resolved environment are pinned; the lock is version-based, not hash-locked. Timing and solver tie-breaking can vary by platform.

## Recorded held-out results

Evaluation: **2024-03-30 00:00 UTC to 2024-04-07 00:00 UTC**, 192 hourly decisions. Development: March 27–29; March 24–26 supplies initial history. The split and policy configuration were declared before evaluation; no tuning was performed. Every method starts at 5 MWh and returns to 5 MWh each UTC midnight.

| Policy | Net profit (€) | Equivalent full cycles | Gap to daily foresight (€) |
|---|---:|---:|---:|
| Constant-energy hold (loss replacement) | -50.81 | 0.048 | 7,343.41 |
| Persistence forecast + MILP | -47.51 | 0.048 | 7,340.12 |
| Seasonal forecast + MILP | 5,958.83 | 16.991 | 1,333.78 |
| Seasonal forecast + DP (101 base states) | 5,954.20 | 16.967 | 1,338.41 |
| Daily perfect foresight + MILP | 7,292.61 | 15.513 | 0.00 |

Seasonal MILP gross revenue was €5,992.86 and throughput cost €34.03. All recorded aggregate terminal residuals were zero; the largest energy/power violations were floating-point scale (<1e-12). Forecast optimization and realized performance are different: a discretized policy can occasionally outperform MILP on realized prices without having a better forecast objective.

See [full metrics](results/backtest.csv), [dispatch audits](results), [environment and configuration](results/environment.json), and [accuracy/timing samples](results/grid_timing.csv). Timing is measured, not extrapolated: 3 repetitions at 10, 24 and 48 intervals for MILP and four DP grids. The 10-interval synthetic MILP net profit is €805.365829; DP error falls from €25.3160 at 21 states to €4.4355 at 161 states. These timings include an initial cold MILP call outside the recorded repetitions for the reference solution and are not process-cold measurements.

## Research design

- Charge/discharge powers are grid-side MW; state is MWh. Losses scale with interval duration, and charging/discharging are mutually exclusive.
- DP chooses exact state-to-state flows and never rounds successor energy. Initial and terminal energies are explicitly included, even off-grid. Feasible grid solutions are lower bounds on continuous perfect-information optima; a coarse grid can be infeasible when the continuous problem is feasible.
- MILP uses SciPy's bundled HiGHS with continuous energy/power and binary operating modes. Non-optimal exits are rejected. Status, relative MIP gap and independent residuals are retained.
- Rolling dispatch uses the same forecasts for DP and MILP, acts for one interval, then carries actual physical energy forward. Future realized prices are accessible only to the separately labelled foresight comparator.
- Conservative information availability is interval end + 24 hours. Seasonal forecasts repeat the latest available price for each UTC clock hour; persistence repeats the last available observation. Historical publication/revision archives are unavailable, so this is an explicit simulation assumption, not a point-in-time vendor-data guarantee.

Read [model](docs/model.md), [data provenance](docs/data.md), and [backtest protocol](docs/backtest.md). Core functionality lives in `src/bess`; the executable example imports the package. CI runs offline correctness tests, lint, and the example.

## Commercial extension (scenario-based)

A separate pre-auction day-ahead replay commits the complete German local delivery-day
schedule at the preceding local noon using only prices from delivery days before
the bidding day. It supports 23/24/25-hour historical delivery days, assumes full
clearing at archived prices, and applies explicit per-MWh trading fees and wear
charges plus pro-rata fixed operating expenses. Compare rolling hourly medians,
last-observation profiles, hold, and a separately identified perfect-foresight
upper bound using DP and MILP.

```sh
python examples/commercial.py
# For a longer hourly snapshot, supply its CSV and local date bounds:
python examples/commercial.py --csv data/long/prices.csv --start 2022-02-01 --stop 2025-01-01
```

The runner writes daily cash-flow tables, scenario summaries and assumptions.
Summary metrics include cash on assumed CAPEX (period, not annualized), loss days,
maximum cash drawdown and historical daily loss VaR/expected shortfall. Tail
estimates from the eight-day example are illustrative only. Default CAPEX
(EUR 3 million), annual fixed OPEX (EUR 30,000), fee (EUR 1/MWh) and wear
(EUR 5/MWh) are assumptions, not verified market tariffs or vendor quotations.
Sensitivity scenarios also use zero and higher variable costs. Wear is a
linear economic proxy, not a physical aging model or actual cash payment.
No debt, tax, investment NPV, imbalance, partial fills, grid charges,
intraday trading or historical price vintages are modeled in the short example.
The daily terminal inventory constraint remains in force. The archived hourly
product is not a representation of current quarter-hour trading.

### Multi-year evaluation and ageing

```sh
python examples/multiyear.py --download
```

This fixed protocol evaluates local delivery dates 2022-01-01 through
2024-12-31, with December 2021 warm-up and a 28-day rolling forecast
window. Monthly downloads preserve raw responses and source metadata;
the runner validates contiguous hourly coverage and records hashes.
It produces daily and aggregate scenario tables. No tuning on evaluation
outcomes is performed. Network errors and incomplete coverage fail explicitly.

The optional ageing model reduces nameplate state of health by 1.5 percentage
points per year plus 0.004 percentage points per nameplate equivalent full
cycle in the base scenario. A higher-fade sensitivity and a no-fade control
are included. These are illustrative parameters, not chemistry-specific
estimates. Capacity updates between delivery days, carrying stored MWh
rather than rescaling inventory. The model stops at its retirement threshold
(70% SOH by default); replacement is not simulated. The daily oracle is
clairvoyant within each day, not a global upper bound when ageing is endogenous.
The wear charge remains a separate economic provision; it is not an actual
cash payment. The model does not resolve temperature, depth-of-discharge
effects, nonlinear ageing or cell-level physics.

### Recorded multi-year results

GitHub Actions [run 46515132412](https://github.com/SaeedAkbare/BESS-Arbitrage-Benchmark/actions/runs/46515132412)
completed successfully, including lint, tests, both examples and the historical
job. Results below are rounded from the recorded job output (source commit
`04252b7edd23df4c816e4dd42406db352366c87f`). The run's
[multi-year artifact](https://github.com/SaeedAkbare/BESS-Arbitrage-Benchmark/actions/runs/46515132412/artifacts/15425336857)
contains the generated tables and downloaded snapshots; Actions artifacts expire.

Evaluation: 1,096 local delivery days (2022–2024), 5 MW / 10 MWh nameplate.
Base scenario: EUR 1/MWh fee, EUR 5/MWh wear provision, EUR 30,000/year
fixed OPEX, EUR 3 million assumed CAPEX, and illustrative capacity fade.

| Policy | Three-year economic surplus (EUR, rounded) | Final SOH | Loss days |
|---|---:|---:|---:|
| Hold | -109,350 | 95.47% | 1096 |
| Last profile + MILP | 618,029 | 88.59% | 172 |
| Median profile + MILP | 743,805 | 88.19% | 114 |
| Median profile + DP | 741,550 | 88.18% | 113 |
| Daily oracle + MILP | 972,065 | 88.59% | 19 |

![Economic surplus across no-fade, base and higher-cost/higher-fade scenarios](docs/figures/cost-sensitivity.svg)

![Final modelled battery state of health across the three scenarios](docs/figures/battery-health.svg)

Figures use rounded values from the successful workflow linked above. They show aggregate results, not independently reconstructed daily trajectories.

For median MILP, the no-fade scenario returned EUR 781,217 and the
higher-cost/higher-fade scenario EUR 366,500. Base-case period surplus
divided by assumed CAPEX is 24.79% (not annualized, not IRR).
Maximum cumulative daily economic-surplus drawdown is approximately EUR 809.
The wear provision is not an actual cash payment; these are scenario economics,
not realized trading returns. The oracle is not an attainable policy or
a global upper bound with endogenous ageing. The archive is not vintage data,
and full auction clearing is assumed. The figures do not establish bankability.


## Scope and next research steps

The original eight-day benchmark alone cannot establish robustness. The commercial extension adds a three-year replay, scenario fees and a pre-auction schedule, but does not model actual bid acceptance, imbalance settlement, network charges, liquidity, availability or market impact. A historical day-ahead-price replay is not an executable market strategy. The throughput cost is an illustrative linear wear proxy, not a calibrated lifetime model.

1. Extend the completed three-year evaluation to other markets and newer periods, with a predeclared policy-selection protocol and uncertainty estimates.
2. Add interval-aware rolling policies and a verified 15-minute historical adapter; the optimization core already supports variable durations, while this importer/backtest deliberately accepts hourly data only.
3. Archive publication/revision vintages and implement market-specific bidding and settlement mechanics.
4. Calibrate cycle/calendar aging and add degradation sensitivity studies.
5. Add probabilistic forecasts and stochastic/robust control, with matched information and terminal treatment.
6. Add memory profiling, solver-version reporting beyond SciPy, hash-locked supply-chain artifacts, and longer repeated timing runs.

## Attribution and licensing

Inspired by [SaeedAkbary/BESS_DynamicProgramming_vs_MILP](https://github.com/SaeedAkbary/BESS_DynamicProgramming_vs_MILP), source revision `83823691195d0666942afe633e2dd629a1fe77d8`. The example price vector and battery assumptions retain that project's lineage. Its MIT license is preserved verbatim in [LICENSE](LICENSE); this implementation is independently organized.

Historical prices: **Bundesnetzagentur | SMARD.de, via Fraunhofer ISE Energy-Charts**, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Data are converted to UTC and filtered to the declared interval without imputation. Their license is separate from the software MIT license. See the exact response license and retrieval/hash information in [metadata](data/historical/metadata.json).
