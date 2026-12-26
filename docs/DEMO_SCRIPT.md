# 2–3 Minute Live Demo Script

*(See [DEMO_SCRIPT_FINAL.md](DEMO_SCRIPT_FINAL.md) for the complete stage-by-stage narration and backup plan.)*

## Preparation
1. Launch app: `.\scripts\run_app.bat`
2. Confirm header shows `Prototype — not for real-road deployment`.

## Minute 0:00 – 0:45 | Scenario A: Restricted Sight Distance
1. Select **Scenario Simulation** -> `demo_restricted_sight`.
2. Click **Run Full Replay & Log**, then scrub **Replay Step** to Step `5` (`t = 2.5 s`).
3. Point out `HIGH_RISK`, **Model Advisory Speed** (`47.9 km/h`), and **Stopping Distance** (`63.7 m`) exceeding **Sight Distance** (`45.0 m`). (Note: after `t = 7.5 s`, the vehicle exits the hazard zone and clears to `NORMAL_MONITORING`.)
4. Open **Why this alert?** and the **Risk Analysis** tab to show the SI formula and bar chart.

## Minute 0:45 – 1:30 | Scenario B: Two-Vehicle Conflict & Narrow Road
1. Switch scenario to `demo_oncoming_conflict`, click **Run Full Replay & Log**, and scrub to Step `10` (`t = 5.0 s`).
2. Point out `SHARED_LANE_HALF_SIGHT_DISTANCE` (`4.5 m` road width halves sight distance to `27.5 m`, advisory `33.2 km/h`), both vehicles approaching `100 m`, `HIGH_RISK` / `HIGH_CONCERN`, and **Conflict ETA Windows** (`A[...] B[...]`).

## Minute 1:30 – 2:15 | Scenario C: Fail-Safe Communication Fault
1. Switch scenario to `demo_communication_fault` and click **Run Full Replay & Log**.
2. Scrub to Step `2` (`t = 1.0 s`) to show initial `HIGH_RISK` with Node B `ONLINE`, then scrub to Step `24` (`t = 12.0 s`) and open **Node Simulation** tab to show `Node B` `OFFLINE` and `System Health: DATA_UNCERTAIN`.

## Minute 2:15 – 2:45 | Video Perception & Event Export
1. Switch sidebar mode to **Video Perception**, choose **Synthetic Road Scene (Calibrated Demo)**, and click **Process Video Sequence**.
2. Toggle **Use Synthetic 800x450 Calibration** off (or switch to **Bundled Demo Clip**) and re-run to show uncalibrated/mismatched video reports `DATA_UNCERTAIN` / `UNCERTAIN` instead of fabricating `km/h`.
3. Open **Event History** tab and demonstrate **Download Events CSV** / **JSON**.
