# NETRA-SafeSpeed — 2-Minute Final Demonstration Script

**Total Target Time:** 2:00 – 2:30  
**Pre-Demo Check:**  
- Ensure `.\.venv\Scripts\python.exe scripts\generate_demo_video.py` has been run.  
- Launch dashboard: `.\scripts\run_app.bat` (open `http://localhost:8501`).  
- Confirm header shows `Prototype — not for real-road deployment`.

---

## Stage 1 (0:00 – 0:25) | Physics-Informed Speed Advisory & Warning Clearing (Scenario A)
- **Action:** Sidebar **Operating Mode** = `Scenario Simulation`, **Demo Scenario** = `demo_restricted_sight`. Click **Run Full Replay & Log**, then scrub **Replay Step** to Step `5` (`t = 2.5 s`). Open **Why this alert?** and click the **Risk Analysis** tab.
- **Narration:** *"NETRA-SafeSpeed is a software-first road-risk advisory prototype. Here, available sight distance is 45 m. Our SI stopping-distance model derives a model-based advisory speed of 47.9 km/h. Because the vehicle approaches at 64.8 km/h (18 m/s), its stopping distance (63.7 m) exceeds sight distance, triggering `HIGH_RISK` with a full JSON inputs snapshot. Once the vehicle exits the hazard zone (t >= 7.5 s), the warning clears to `NORMAL_MONITORING`—which means no trigger observed, never a green 'guaranteed safe' light."*
- **Expected Output:** Step `5` (`t = 2.5 s`) shows `HIGH_RISK`, `Model Advisory Speed: 47.9 km/h`, `Stopping Distance: 63.7 m`, `Sight Distance: 45.0 m`. Step `20` (`t = 10.0 s`) shows `NORMAL_MONITORING`.

## Stage 2 (0:25 – 0:55) | Two-Vehicle Conflict & Narrow-Road Hazard (Scenario B)
- **Action:** Return to **Live / Replay**, switch **Demo Scenario** to `demo_oncoming_conflict`, click **Run Full Replay & Log**, then scrub **Replay Step** to Step `10` (`t = 5.0 s`).
- **Narration:** *"In Scenario B, a narrow 4.5 m shared-lane road conservatively halves usable sight distance (55 m -> 27.5 m, advisory 33.2 km/h). At t = 5.0 s, Node A and Node B report opposing vehicles whose conservative ETA intervals overlap at the 100 m conflict point—triggering `HIGH_RISK` / `HIGH_CONCERN` and displaying both ETA windows."*
- **Expected Output:** Step `10` (`t = 5.0 s`) shows `HIGH_RISK`, `SHARED_LANE_HALF_SIGHT_DISTANCE` flag, both vehicles on the road schematic, `Conflict ETA Windows: A[...] B[...]`, and `Conflict Status: HIGH_CONCERN`. (Step `24` at `t = 12.0 s` clears to `NORMAL_MONITORING` after both vehicles exit the hazard zone.)

## Stage 3 (0:55 – 1:30) | Communication Failure & Fail-Safe Uncertainty (Scenario C)
- **Action:** Switch **Demo Scenario** to `demo_communication_fault`. Click **Run Full Replay & Log**, scrub **Replay Step** to Step `2` (`t = 1.0 s`) to show active `HIGH_RISK` while Node B is `ONLINE`, then move slider to Step `24` (`t = 12.0 s`). Open **Node Simulation** tab.
- **Narration:** *"Scenario C models an initially hazardous opposing approach under reduced dusk visibility (`HIGH_RISK` at t = 1.0 s). At t = 3.0 s, Node B disconnects. Once TTL and heartbeat expire, the system refuses to guess 'all clear' and transitions to `DATA_UNCERTAIN`."*
- **Expected Output:** At `t = 1.0 s`, `HIGH_RISK` and both nodes `ONLINE`; at `t = 12.0 s`, `Node B` card shows `OFFLINE`, `System Health: DATA_UNCERTAIN`, and channel log shows timeout/loss events.

## Stage 4 (1:30 – 2:10) | Calibrated Video Perception, Uncalibrated Guard & Export
- **Action:** Switch **Operating Mode** to `Video Perception`. Select `Synthetic Road Scene (Calibrated Demo)` with **Use Synthetic 800x450 Calibration** checked, click **Process Video Sequence**. Then uncheck calibration (or switch to `Bundled Demo Clip`) and click **Process Video Sequence**. Open **Event History** tab and click **Download Events CSV**.
- **Narration:** *"Video mode runs Detector -> Tracker -> Homography -> MotionEstimator -> StateMachine for single-vehicle stopping distance. When calibrated, it estimates speed; when uncalibrated or source-mismatched, it isolates calibration and reports `DATA_UNCERTAIN` / `UNCERTAIN` instead of fabricating km/h. All events export cleanly to CSV/JSON."*
- **Expected Output:** Calibrated run shows valid speed & provenance `SYNTHETIC CALIBRATED VIDEO`; uncalibrated/mismatched run shows `DATA_UNCERTAIN`.

---

## Failure Recovery & Backup Plan
- **If a live video/webcam fails:** The dashboard catches the error, clears stale video state, and displays a friendly error; switch immediately to `Synthetic Road Scene` or `Scenario Simulation`.
- **If Streamlit freezes during presentation:** Keep a pre-recorded 2-minute screen capture of the 4 stages above ready, plus `.\.venv\Scripts\python.exe -m pytest tests -v` output (`72 passed`).
