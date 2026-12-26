# Honest Limitations & Implementation Status

> **Prototype — not for real-road deployment.**

## Prototype Status Matrix

- **Implemented:** SI-unit stopping-distance engine, advisory-speed inversion, 1D conflict ETA-interval predictor, fail-safe state machine with hysteresis (integrated in both Scenario Simulation and Video Perception), YAML scenario loader, OpenCV MOG2 + tracker + source-isolated homography motion & direction estimator, local event store + CSV/JSON export, Streamlit dashboard with explicit data provenance.
- **Video perception scope:** Camera mode evaluates **single-vehicle stopping-distance and advisory-speed risk** only (`opposing_vehicle=None`). Cooperative two-vehicle conflict prediction is demonstrated in **Scenario Simulation** mode.
- **Dashboard & adapter caveats:**
  - Webcam mode performs **finite capture/replay**, not continuous real-time live streaming.
  - Custom homography calibration is currently **programmatic** (`build_homography_calibration`); the dashboard exposes the synthetic calibration toggle.
  - JSONL file persistence is implemented in `EventStore(jsonl_path=...)`, while the dashboard's default `EventStore()` runs in-memory with CSV/JSON download.
  - `UltralyticsYoloDetector` is a code-level optional adapter and is not currently selectable in the dashboard UI.
- **Tested with synthetic scenarios:** Verified via `pytest` (see `docs/TEST_PLAN.md` for exact test counts and results).
- **Demonstrated with recorded video:** Tested on locally generated `assets/demo_video/demo_rural_approach.mp4`.
- **Simulated:** Two-node roadside communication (`Node A` / `Node B`), channel latency, packet loss, TTL expiry, and node disconnect.
- **Proposed:** Physical ESP32/radar/camera roadside hardware, ESP-NOW field deployment, solar/battery enclosure, and road-facing LED signage.
- **Not validated:** Real-world crash reduction, field speed-measurement accuracy on public roads, and multi-weather sensor reliability.

## Physics & Perception Limitations

- Stopping distance assumes a level road, constant friction coefficient, and simplified reaction time; it excludes road grade, ABS, tire/brake wear, and load variation.
- Planar homography assumes a flat road surface; steep crests, dips, or camera vibration invalidate calibration.
- OpenCV MOG2 motion detection is sensitive to lighting changes and camera shake; it is a lightweight fallback for offline PoC demonstration.
