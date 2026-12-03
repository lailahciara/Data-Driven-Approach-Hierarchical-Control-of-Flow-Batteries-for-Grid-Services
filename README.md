# ASCEND IEEE118 — LSTM + MILP + reduced flow battery

This extends the previous hybrid ZIP, retaining the synthetic, historical and forecast modes. New `integrated` mode connects the demand LSTM, price-taking storage MILP, a stateful ideal-series electrochemical flow-battery approximation, and hourly AC post-checks on the same IEEE 118-bus benchmark. It is not Yale's full validated model or a grid-constrained OPF.

## VS Code (macOS)

Open the extracted folder containing main.py. In its terminal:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python main.py integrated --skip-grid --days 2 --epochs 15 --train-days 60
python main.py integrated --bus 29 --days 2 --epochs 15 --train-days 60
```

`--bus 29` is an illustrative **zero-based Pandapower index** (inspect `create_grid().bus` to confirm labels); not a scientifically selected placement. `--skip-grid` exercises LSTM, MILP and battery, without AC; no grid results are generated. Without it, each selected hour is solved twice using actual demand: no battery, and the delivered signed AC injection at the chosen bus. Old modes continue to work, e.g. `python main.py synthetic --days 1`.

## Historical case studies

Create separate hourly, consecutive UTC CSVs for instance, PJM and ISO_NE, with a consistent region and pricing node/zone and columns `timestamp,actual_mw,da_lmp,rt_lmp`. MW and USD/MWh; no real data bundled. Default chronological cutoff is 2025-01-01 UTC. Use 2023–2025 data. DA LMP must be known at dispatch issuance; align issue time and market clock before running. This code does not verify historical DA publication time. Forecasts use only past observed load. RT LMP is only used ex post in settlement. Load-only existing `forecast` mode still accepts `timestamp,actual_mw`.

```bash
python main.py integrated --market PJM --csv data/PJM/load.csv --bus 29 --epochs 15 --days 2
python main.py integrated --market ISO_NE --csv data/ISO_NE/load.csv --bus 29 --epochs 15 --days 2
```

Synthetic training and holdout are separate from the real-data models. Synthetic DA/RT prices are identical assumed curves, not market observations. The synthetic experiment uses a controlled daily/weekly demand profile plus random variation. Model training uses the previous 168 hours to forecast 24 hours; inputs/targets are centered by the training mean (`mw/reference_mw - 1`). The LSTM is a proposed supervised baseline, not RL and not a learned electrochemical model. All complete holdout forecast blocks are scored; dispatch/AC uses the first requested days. Tune on a separate chronological validation set before final test claims.

## Equations and provenance

Local provided sources: `ASCEND.pdf` slides 5–10 and 12, and `power grid equations draft.pdf`. `battery/flow_battery.py` implements a balanced single-couple ideal shared-inventory approximation, not the full connected shunt/hydraulic model.

`ASCEND.pdf`
- Slides 5–6 / report (5.1–5.8): Nernst bulk potential, symmetric Butler–Volmer inverse with surface-film concentrations, cell voltage = OCV + ohmic + activation + mass-transfer polarization. Native positive current is charging; local oxidation-positive currents are I and -I at the two electrodes.
- Slide 9 / report (7.2, 8.1): series cell voltages and per-side tank + N times cell holdup volume; includes assumed bus resistance.
- Report (7.3–7.4, 8.7): shared-inventory Faraday balance and species-based SOC; balanced single-couple assumption, explicit 5-minute substeps (reduce step and compare for convergence). SOC bounds 0.1–0.9 are added supervisory assumptions, not Yale's native implemented SOC constraint. Terminal current and voltage and film limits are applied at substep start.
- Slide 8 / report (4.2, 11.1–11.6): requested power root solve, discharge power maximum on normal branch, curtailment. Reduced model uses export-positive AC MW externally and native charging-positive current internally; hourly outputs average substeps.
- Slide 10 / report (10.7): fixed pump head/flow with separate electrical auxiliary demand. Here pumps are assumed AC supplied, both sides, on during active operation and off at idle. Inverter efficiency is assumed; pump energy is counted once. `shunt_current()` is a diagnostic helper from slide 10, **not** a coupled shunt solver. Tank/cell gradients, shunt chemistry, multispecies, calibrated hydraulics and decay are not represented. No claim of full reproduction.
- `BatteryParameters`: 100 series cells/module, 1000 identical independent parallel modules, assumed material/geometry parameters, 1000 L per side/module, approximate 32.16 MWh nominal energy proxy, 10 MW scheduler cap. These are hypothetical scaling choices, not measured parameters or validated grid-scale equipment. Actual delivered power depends on physical constraints. Change only with defensible data. The laboratory slide 11 is milliwatt-scale, not a grid-scale validation.
- `battery/interface.py`: contract for future Yale adapter. Obtain original plant code, parameters, state API and inverter/auxiliary definitions; convert DC W and polarity to grid AC MW at a single boundary.

## Dispatch and verification

`optimization/milp_dispatch.py` uses SciPy HiGHS MILP. It minimizes DA energy purchases minus sales + assumed throughput charge ($2/MWh) + peak penalty ($20/MW). Energy proxy uses nominal capacity and constant 0.88 charge/discharge efficiency; binary mode prohibits simultaneous charge/discharge, and planned end energy equals planned initial energy. It is not a generator production-cost OPF, and does not enforce bus/branch constraints within the optimization. Each new day starts from actual chemical SOC feedback converted to the proxy; intra-day requested power is open-loop. Battery physical limits can cause deviation and terminal SOC drift. AC grid post-check uses actual delivered power, not requested power, and fixed benchmark generator dispatch. No automatic grid feedback, generator redispatch or LPAC yet. 

## Results

`results/integrated/<SYNTHETIC|PJM|ISO_NE>/<component_test|grid_run>/`

- `forecast_predictions.csv`, `forecast_accuracy.csv`, `training_history.csv`, `lstm.pt`: holdout predictions, persistence comparison, training MSE, checkpoint with normalization.
- `battery_hourly.csv`: requests and actual AC/DC power, chemical SOC, current, stack voltage, polarization, pump energy, curtailment, DA and RT settlement.
- `battery_metrics.csv`: tracking MAE/RMSE, active request-hour tracking success (within max(0.1 MW, 5% of request), provisional threshold), energy-magnitude delivery rate, curtailment, final SOC and gross settlement revenue. Revenue is not net profit; final SOC may differ, and no equal-end-state economic benefit is established.
- `baseline_ac/`, `battery_ac/`, `grid_success_rates.csv`: only if AC ran. Success counts convergence and the five original monitored constraints; not certification of electrical feasibility.
- `assumptions.json`: parameters, data provenance and operating assumptions.

Existing results are overwritten when repeating the same run path. Back up prior results. No original local modifications/results from your Mac are included: this is based on the last supplied ZIP.

## Verification in this environment

7 unit tests passed, covering charge/discharge sign, Faraday balance, pump accounting, idle, curtailment, step refinement, shunt helper, MILP bounds/terminal target and synthetic cutoff. A 48-hour component smoke test (60 synthetic training days, 7 held-out days, 15 epochs, seed 42) ran successfully; see `example_test_outputs/`. Pandapower was unavailable here, so full IEEE118 AC coupling has not been executed. No historical data or Yale original executable plant was supplied. These outputs are software verification, not final research findings.

## Citations