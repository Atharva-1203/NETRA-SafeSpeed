# NETRA-SafeSpeed

**Networked Early Threat Recognition & Road-risk Advisory — SafeSpeed**

> **Prototype — not for real-road deployment.**  
> NETRA-SafeSpeed is a software-first hackathon proof of concept for rural road and highway risk advisory. It is not a certified traffic-control device, speed-enforcement tool, or substitute for road signs, human judgement, or professional road engineering.

## Features Implemented

- **Physics-Informed Stopping Distance & Advisory Speed:** SI-unit calculation (`SSD = v*t + v^2/(2*a)`) and sight-distance inversion (`src/netra/safety/`).
- **Temporal Conflict Predictor:** Conservative ETA-interval overlap at a configured conflict point (`POTENTIAL_CONFLICT`, `HIGH_CONCERN`, `NO_CONFLICT_OBSERVED`, `UNKNOWN`).
- **Fail-Safe Safety State Machine:** Hysteresis/debounce without delaying `HIGH_RISK`, and no green "guaranteed safe" state.
- **Two-Node Communication Simulation:** Seeded latency, packet loss, duplicate/out-of-order rejection, TTL expiry, and heartbeat timeout (`DATA_UNCERTAIN` on node fault).
- **Calibration-Aware Video Perception:** `FileVideoSource`, `WebcamVideoSource`, and `SyntheticRoadVideoSource` with OpenCV MOG2 motion detection (plus optional Ultralytics YOLO adapter), `SimpleTracker`, and planar homography calibration. Uncalibrated video never fabricates `km/h`.
- **Interactive Dashboard & Export:** 6-tab Streamlit dashboard with replay controls, "Why this alert?" explanations, and CSV/JSON event export.

## Quick Start (Windows / PowerShell)

1. Create and activate the virtual environment:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Launch the dashboard:
   ```powershell
   .\scripts\run_app.bat
   ```
   Or directly:
   ```powershell
   .\.venv\Scripts\python.exe -m streamlit run app.py
   ```
3. Run the automated test suite:
   ```powershell
   .\scripts\run_tests.bat
   ```

## Troubleshooting

- **Missing webcam or local video:** The app displays a friendly error and lets you switch to **Synthetic Road Scene** or **Scenario Simulation** without crashing.
- **Uncalibrated video shows `UNCERTAIN`:** This is intentional; enable **Use Synthetic 800x450 Calibration** for the synthetic demo. Custom homography calibration for external cameras is currently programmatic via `build_homography_calibration()`.
- **Webcam & YOLO notes:** Webcam mode captures a finite frame batch for replay (not continuous live streaming). `UltralyticsYoloDetector` is a code-level optional adapter; the dashboard uses OpenCV MOG2 motion detection by default.
- **Event storage:** The dashboard records session events in memory with CSV/JSON export; `EventStore(jsonl_path=...)` supports JSONL persistence programmatically.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [Risk & Physics Model](docs/RISK_MODEL.md)
- [Calibration Guide](docs/CALIBRATION_GUIDE.md)
- [Test Plan & Results](docs/TEST_PLAN.md)
- [Data & Licenses](docs/DATA_AND_LICENSES.md)
- [Honest Limitations](docs/LIMITATIONS.md)
- [Hardware Roadmap (Proposed Only)](docs/HARDWARE_ROADMAP.md)
- [Demo Script (2–3 min)](docs/DEMO_SCRIPT.md)
- [Submission Summary](docs/SUBMISSION_SUMMARY.md)
- [Decisions Log](docs/DECISIONS.md)
