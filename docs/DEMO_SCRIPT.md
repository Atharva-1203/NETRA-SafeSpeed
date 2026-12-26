# 2–3 Minute Live Demo Script

## Preparation
1. Launch app: `.\scripts\run_app.bat`
2. Confirm header shows `Prototype — not for real-road deployment`.

## Minute 0:00 – 0:45 | Scenario A: Restricted Sight Distance
1. Select **Scenario Simulation** -> `demo_restricted_sight`.
2. Click **Run Full Replay & Log**.
3. Point out the advisory state (`HIGH_RISK`), **Model Advisory Speed** (`~47.9 km/h`), and **Stopping Distance** (`~63.7 m`) exceeding **Sight Distance** (`45.0 m`).
4. Open **Why this alert?** and the **Risk Analysis** tab to show the SI formula and bar chart.

## Minute 0:45 – 1:30 | Scenario B: Two-Vehicle Conflict
1. Switch scenario to `demo_oncoming_conflict` and click **Run Full Replay & Log**.
2. Scrub the **Replay Step** slider back to an active conflict step (around `t = 4.0s – 6.5s`, e.g., Step `10`) where both vehicles approach the `100 m` conflict point. (Note: the final step at `t = 12.0s` occurs after the vehicles have passed each other and returns to `NORMAL_MONITORING`.)
3. Point out `CONFLICT_RISK` and both vehicles' **Conflict ETA Windows** (`A[...] B[...]`).

## Minute 1:30 – 2:15 | Scenario C: Fail-Safe Communication Fault
1. Switch scenario to `demo_communication_fault`.
2. Step from `t = 0.0s` (initially `HIGH_RISK` due to opposing traffic under reduced visibility), then click **Run Full Replay & Log** to advance past `t = 3.0s`.
3. Open **Node Simulation** tab: show `Node B` transitioning to `OFFLINE` after `t = 3.0s`.
4. Point out that the system transitions to `DATA_UNCERTAIN` rather than pretending to have complete information.

## Minute 2:15 – 2:45 | Video Perception & Event Export
1. Switch sidebar mode to **Video Perception**, choose **Synthetic Road Scene (Calibrated Demo)**, and click **Process Video Sequence**.
2. Note the `DATA PROVENANCE: SYNTHETIC CALIBRATED VIDEO` banner and single-vehicle SSD scope.
3. Toggle **Use Synthetic 800x450 Calibration** off (or switch to **Bundled Demo Clip**) and re-run to show uncalibrated/mismatched video reports `DATA_UNCERTAIN` / `UNCERTAIN` instead of fabricating `km/h`.
4. Open **Event History** tab and demonstrate **Download Events CSV** / **JSON**.
