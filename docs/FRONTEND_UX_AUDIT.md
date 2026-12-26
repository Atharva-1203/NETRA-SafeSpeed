# NETRA-SafeSpeed — Frontend UX/UI Audit & Judge Experience Report

**Audit Date:** 2026-12-26  
**Scope:** UI-only optimization of [app.py](../app.py) and [components.py](../src/netra/dashboard/components.py) (zero backend safety-logic or threshold modifications).

## 1. Initial Usability Issues Found
1. **No Judge Onboarding:** Launching the app dropped evaluators directly into raw scenario IDs (`demo_restricted_sight`) and simulation sliders without explaining what NETRA does or how to interpret outputs.
2. **Dead / Non-Switching Navigation:** Using `st.tabs` prevented buttons on an Overview screen from programmatically switching views, and switching between Video and Simulation required finding a sidebar radio control.
3. **Mixed Input vs. Output Metrics:** Assumed/estimated inputs were not visually separated from model-calculated outputs.
4. **Missing Risk State Legend:** The 6 safety states lacked a unified visual legend explaining why `NORMAL_MONITORING` is not a green "safe" light.
5. **Multi-Click Demo Flow:** Judges had to manually select scenarios and scrub to `Step 5` (Scenario A), `Step 10` (Scenario B), or `Step 24` (Scenario C) to see the key risk transitions.

## 2. Design Decisions & Improvements Implemented
- **Cohesive Visual System:** Deep navy/charcoal theme (`#0B111A` / `#131C2B`) with teal/cyan technical accents (`#2DD4BF`), amber caution (`#F59E0B`), orange conflict (`#F97316`), red high risk (`#EF4444`), neutral gray uncertain (`#94A3B8`), and purple fault (`#A855F7`). No green "guaranteed safe" state.
- **Judge-First `Overview` Home Page:** Displays project identity, `SOFTWARE PROOF OF CONCEPT | SYNTHETIC TESTED | FIELD VALIDATION PENDING` status pill, problem statement, `PERCEIVE / PREDICT / ADVISE` cards, 3 functional launch buttons, and the 6-state Risk State Legend.
- **Guided Judge Demo Sidebar:** 5 one-click presets (`1. Restricted Sight`, `2. Two-Vehicle Conflict`, `3. Comm Fault / Uncertain`, `4. Calibrated Video Perception`, `5. Uncalibrated Guard`) that configure the scenario/video, jump to the key moment, and switch views automatically.
- **Scenario Briefs & Clear Input/Output Separation:** Plain-language explanations (*What is happening?*, *Assumed inputs*, *What NETRA calculates*, *What to observe*), `Jump to Key Moment` button, and grouped `Inputs (Measured / Estimated / Scenario-Assumed)` vs. `Model-Calculated Outputs (Decision-Support Only)` metric rows.
- **Architecture & Legend Page:** Visual `PERCEIVE → PREDICT → ADVISE` flow, embedded `presentation/NETRA_System_Architecture.png`, full 6-state legend, and explicit Node A/B simulated-vs-proposed disclosure.

## 3. Verification Executed
- `.\.venv\Scripts\python.exe -m compileall -q src tests app.py` → Exit code `0`
- `.\.venv\Scripts\python.exe -m pytest tests -v` → **`72 passed in 10.91s`** (`0 failed`, `0 skipped`, `0 errors`)
- Live Streamlit server verified at `http://localhost:8501/_stcore/health` → `200 ok`

## 4. Remaining UI Limitations
- Custom 4-point homography calibration for external cameras remains programmatic (`build_homography_calibration`) rather than a clickable canvas widget.
- Webcam mode performs finite frame-batch capture/replay rather than continuous real-time streaming.
- Browser-captured screenshots were not saved to `docs/screenshots/` after the browser subagent was canceled.

## 5. Final Judge Demo Flow (60–120 Seconds)
1. Open `http://localhost:8501` → review **Overview** (30-second orientation + Risk State Legend).
2. Sidebar **1. Restricted Sight (Scenario A)** → `HIGH_RISK`, 47.9 km/h advisory vs. 63.7 m SSD.
3. Sidebar **2. Two-Vehicle Conflict (Scenario B)** → `HIGH_RISK` / `HIGH_CONCERN`, narrow-road half sight distance, both ETA windows.
4. Sidebar **3. Comm Fault / Uncertain (Scenario C)** → `Node B OFFLINE`, `DATA_UNCERTAIN` fail-safe.
5. Sidebar **4. Calibrated Video Perception** & **5. Uncalibrated Guard** → calibrated speed vs. `DATA_UNCERTAIN` / `UNCERTAIN`.
6. Top nav **Architecture & Legend** & **Results & Events** → architecture diagram, status table, and CSV/JSON export.
