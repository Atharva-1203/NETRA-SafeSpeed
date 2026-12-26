# NETRA-SafeSpeed — 2-Minute Final Demonstration Script

**Total Target Time:** 2:00 – 2:30  
**Pre-Demo Check:**  
- Ensure `.\.venv\Scripts\python.exe scripts\generate_demo_video.py` has been run.  
- Launch dashboard: `.\scripts\run_app.bat` (open `http://localhost:8501`).  
- Confirm header shows `Prototype — not for real-road deployment`.

---

## Stage 1 (0:00 – 0:25) | Normal Monitoring & Baseline
- **Action:** Sidebar **Operating Mode** = `Scenario Simulation`, **Demo Scenario** = `demo_oncoming_conflict`, **Replay Step** slider = `0` (`t = 0.0 s`).
- **Narration:** *"NETRA-SafeSpeed is a software-first road-risk advisory prototype. At the start of a scenario, both roadside nodes are online and the system is in `NORMAL_MONITORING`—which explicitly means no trigger is observed yet, never a green 'guaranteed safe' light."*
- **Expected Output:** `System Health: NORMAL_MONITORING`, `DATA PROVENANCE: SYNTHETIC SCENARIO`, Node A & Node B `ONLINE`.

## Stage 2 (0:25 – 0:55) | Physics-Informed Speed Advisory (Scenario A)
- **Action:** Switch **Demo Scenario** to `demo_restricted_sight`. Click **Run Full Replay & Log**. Open **Why this alert?** and click the **Risk Analysis** tab.
- **Narration:** *"Here, available sight distance is 45 m. Our SI stopping-distance model derives a model-based advisory speed of ~47.9 km/h. Because the approaching vehicle is at 64.8 km/h (18 m/s), its estimated stopping distance (~63.7 m) exceeds sight distance, triggering `HIGH_RISK` with a full JSON snapshot of the inputs."*
- **Expected Output:** `HIGH_RISK`, `Model Advisory Speed: 47.9 km/h`, `Stopping Distance: 63.7 m`, `Sight Distance: 45.0 m`, bar chart in **Risk Analysis**.

## Stage 3 (0:55 – 1:25) | Two-Vehicle Conflict & Narrow-Road Hazard (Scenario B)
- **Action:** Return to **Live / Replay**, switch **Demo Scenario** to `demo_oncoming_conflict`, click **Run Full Replay & Log**, then scrub **Replay Step** to Step `10` (`t = 5.0 s`).
- **Narration:** *"In Scenario B, a narrow 4.5 m shared-lane road halves usable sight distance. At t = 5.0 s, Node A and Node B report opposing vehicles whose conservative ETA intervals overlap at the 100 m conflict point—triggering `CONFLICT_RISK` and displaying both ETA windows."*
- **Expected Output:** `CONFLICT_RISK`, `SHARED_LANE_HALF_SIGHT_DISTANCE` flag, both vehicles on the road schematic, `Conflict ETA Windows: A[...] B[...]`.
- *(Note: The final step at `t = 12.0 s` clears back to `NORMAL_MONITORING` once both vehicles have exited the hazard zone.)*

## Stage 4 (1:25 – 1:50) | Communication Failure & Fail-Safe Uncertainty (Scenario C)
- **Action:** Switch **Demo Scenario** to `demo_communication_fault`. Step once (`t = 0.0 s`) to show initial `HIGH_RISK`, then click **Run Full Replay & Log** (`t = 12.0 s`). Open **Node Simulation** tab.
- **Narration:** *"Scenario C begins in `HIGH_RISK` due to opposing traffic under reduced dusk visibility. At t = 3.0 s, Node B disconnects. Once TTL and heartbeat expire, the system refuses to guess 'all clear' and transitions to `DATA_UNCERTAIN`."*
- **Expected Output:** `Node B` card shows `OFFLINE`, `System Health: DATA_UNCERTAIN`, channel log shows timeout/loss events.

## Stage 5 (1:50 – 2:15) | Calibrated Video Perception & Uncalibrated Guard
- **Action:** Switch **Operating Mode** to `Video Perception`. Select `Synthetic Road Scene (Calibrated Demo)` with **Use Synthetic 800x450 Calibration** checked, click **Process Video Sequence**. Then uncheck calibration (or switch to `Bundled Demo Clip`) and click **Process Video Sequence**.
- **Narration:** *"Video mode runs Detector -> Tracker -> Homography -> MotionEstimator -> StateMachine for single-vehicle stopping distance. When calibrated, it estimates speed; when uncalibrated or mismatched, it isolates calibration and reports `DATA_UNCERTAIN` / `UNCERTAIN` rather than fabricating km/h."*
- **Expected Output:** Calibrated run shows valid speed & provenance `SYNTHETIC CALIBRATED VIDEO`; uncalibrated/mismatched run shows `DATA_UNCERTAIN`.

---

## Failure Recovery & Backup Plan
- **If a live video/webcam fails:** The dashboard catches the error, clears stale video state, and displays a friendly error; switch immediately to `Synthetic Road Scene` or `Scenario Simulation`.
- **If Streamlit freezes during presentation:** Keep a pre-recorded 2-minute screen capture of the exact 5 stages above ready, plus `.\.venv\Scripts\python.exe -m pytest tests -v` output (`72 passed`).
