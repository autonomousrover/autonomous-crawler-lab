# 005 — Motor-trace and compute-energy replay

This experiment connects the DC motor model’s cumulative input energy to the battery ledger. It does not synchronize rigid-body contacts, controller state, GNSS or CPU jobs into a full digital twin. It is an explicit first coupling boundary.

## Method

Resample each executed 8 s motor trace by differencing interpolated cumulative Joules at 1 s edges. This conserves its energy. Repeat an assumed 160 s route duty: mild =80  s flat +40  s at 15° drive +40  s idle; hills =40  s flat +80  s at 30° drive +40  s idle. Compare Pi0/10/100% useful duty and panel0/5W, fully crossed (12 scenarios). Propagate 4 h at 10 s energy intervals, capacity 5.55 Wh initial90% reserve20%, 0.85W primary group plus 0.4 W other, the existing assumed Pi transitions, 90% charging/92% discharge efficiencies and1.5W charge limit. A synthetic constant600W/m² at45°C drives real pvlib PVWatts; this is not predicted trail sunshine.

## Results

| Profile | Pi useful duty | Panel (W) | Mean motor (W) | Mean total (W) | First unserved (min) |
| --- | ---: | ---: | ---: | ---: | ---: |
| mild | 0% | 0 | 1.046 | 2.306 | 92.83333333333333 |
| mild | 0% | 5 | 1.046 | 2.306 | >240 |
| mild | 10% | 0 | 1.046 | 2.938 | 72.66666666666667 |
| mild | 10% | 5 | 1.046 | 2.938 | >240 |
| mild | 100% | 0 | 1.046 | 6.300 | 34.0 |
| mild | 100% | 5 | 1.046 | 6.300 | 56.0 |
| hills | 0% | 0 | 4.410 | 5.670 | 38.333333333333336 |
| hills | 0% | 5 | 4.410 | 5.670 | 65.5 |
| hills | 10% | 0 | 4.410 | 6.302 | 33.166666666666664 |
| hills | 10% | 5 | 4.410 | 6.302 | 54.5 |
| hills | 100% | 0 | 4.410 | 9.664 | 22.333333333333332 |
| hills | 100% | 5 | 4.410 | 9.664 | 30.166666666666668 |

![Mission energy replay](../results/mission/mission.png)

## Interpretation and limits

These modeled motor loads differ greatly from the independent energy study’s assumed 20 W moving load. That discrepancy is the useful result: battery sizing is dominated by an unmeasured drive demand. Repeated startup transients, fixed motor constants, no calibrated ESC loss and no terrain-induced stall mean the replay cannot replace measured current. A motor trace that hold s at 30° under its assumed traction does not prove that the separate rigid-body crawler can climb that grade. Neither model is calibrated, and their drivetrains differ. No mission success is inferred from an energy budget.

Panel input here is a constant sensitivity case; field irradiance, charging protection, SOC-voltage mapping and payload mass remain unvalidated. Reserve clamps served energy and records unserved load rather than silently pretending the mission completed. Exact CSV input hashes are preserved in summary.json. All battery ledgers are checked for conservation.

## Reproduce

`MPLCONFIGDIR=/tmp/crawler-mpl XDG_CACHE_HOME=/tmp/crawler-cache .venv/bin/python -m experiments.mission`

Run the drive model first. Inspect results/mission/summary.json and the12 time-series CSVs. Test resampling energy conservation and the connected ledgers with tests/test_mission.py.
