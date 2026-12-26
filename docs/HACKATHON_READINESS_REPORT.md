# NETRA-SafeSpeed — Hackathon Readiness Report

## 1. What Is Implemented
- SI-unit stopping sight distance (`SSD`) & model-based advisory speed inversion, including conservative half-sight-distance on narrow (`< 5.5 m`) roads.
- 1D temporal arrival-window conflict predictor (`ETA` intervals) + stopped/closing hazard-zone vehicle detection + warning clearing upon hazard exit.
- Explainable `RiskEngine` and `SafetyStateMachine` (hysteresis, immediate `HIGH_RISK`/`SYSTEM_FAULT`, no guaranteed-safe green state).
- Two-node software communication simulator (`HazardMessage`, seeded latency/loss/duplicates, chronological `receive_due()`, TTL/skew/dedup/heartbeat checks, position extrapolation).
- Single-vehicle video perception pipeline (`SyntheticRoadVideoSource`, `FileVideoSource`, `WebcamVideoSource`, OpenCV MOG2 + optional YOLO adapter, `SimpleTracker` with observation-age freshness, source-isolated homography with reprojection RMSE checks, blank-frame `SYSTEM_FAULT`).
- 6-tab Streamlit dashboard with explicit provenance banners, CSV/JSON export, and Video/Scenario mode separation.

## 2. What Has Been Tested
- `.\.venv\Scripts\python.exe -m pytest tests -v`: **72 passed in 25.36s** (`0 failed`, `0 skipped`, `0 errors`).
- `.\.venv\Scripts\python.exe -m compileall -q src tests app.py`: Exit code `0`.
- End-to-end synthetic video speed accuracy verified within `<= 1.0 m/s` at `5, 10, 12, 16, 20 m/s`.
- Streamlit dashboard verified live at `http://localhost:8501` (`/_stcore/health` → `200 ok`).

## 3. What Remains Unvalidated
- Real-world public-road speed accuracy, crash reduction, and multi-weather sensor robustness.
- Physical ESP32-S3 / 24 GHz radar / ESP-NOW / solar hardware (proposed only in `docs/HARDWARE_ROADMAP.md`).

## 4. Strengths & Remaining Weaknesses
- **Strengths:** Clean modular architecture, genuine physics/conflict math, rigorous fail-safe handling, and honest provenance labeling.
- **Weaknesses:** MOG2 sensitivity to real-world lighting/shake, flat-plane homography assumption, programmatic-only custom calibration UI, and single-vehicle camera scope.

## 5. Submission Readiness & Recommended Final Actions
**Status:** **Submission-Ready (Software PoC + Docs + Pitch Deck + Diagram).**  
**Recommended manual actions:**
1. Visually review [NETRA_SafeSpeed_Hackathon_Pitch.pptx](file:///d:/Projects/NETRA/presentation/NETRA_SafeSpeed_Hackathon_Pitch.pptx) in PowerPoint.
2. Record a 2-minute backup demo video following [DEMO_SCRIPT_FINAL.md](file:///d:/Projects/NETRA/docs/DEMO_SCRIPT_FINAL.md).
3. Push the new `presentation/` and `docs/` files to GitHub and submit on the IIT Madras portal before 30 December 2026.
