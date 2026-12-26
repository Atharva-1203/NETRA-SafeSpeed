# Test Plan & Execution Report

## Fixture Generation Step

Before running tests that read the bundled synthetic MP4 clip (`assets/demo_video/demo_rural_approach.mp4`), generate the fixture locally:

```powershell
.\.venv\Scripts\python.exe scripts\generate_demo_video.py
```

## How to Run

```powershell
.\.venv\Scripts\python.exe -m compileall -q src tests app.py
.\.venv\Scripts\python.exe -m pytest tests -v
```

Or using the batch helper:

```powershell
.\scripts\run_tests.bat tests
```

## Test Coverage Summary

| Test File | Scope |
|---|---|
| `tests/unit/test_phase0_smoke.py` | Package version and console/file logging setup |
| `tests/unit/test_stopping_distance.py` | SI unit conversions, zero speed, monotonicity, reaction time, friction, margin states, invalid input rejection |
| `tests/unit/test_advisory_speed.py` | SSD inversion round-trip, monotonic sight-distance response, zero-margin edge case, invalid input handling |
| `tests/unit/test_conflict_predictor.py` | Overlapping ETA intervals, high-concern geometry, separated ETAs, stale/invalid vehicle `UNKNOWN` handling |
| `tests/unit/test_state_machine.py` | Immediate `HIGH_RISK` escalation, exit hysteresis to `NORMAL_MONITORING`, immediate fail-safe to `DATA_UNCERTAIN` |
| `tests/unit/test_message_freshness.py` | Chronological `receive_due()`, TTL expiry, duplicate/out-of-order rejection, heartbeat timeout (`OFFLINE`), Scenario C `DATA_UNCERTAIN`, deterministic repeatability |
| `tests/unit/test_video_and_perception.py` | Missing video graceful failure, synthetic road + MOG2 + tracker + overlay pipeline, generated MP4 read, stale track expiry, unavailable detector |
| `tests/unit/test_calibration.py` | Synthetic 800x450 homography projection, `source_tag` isolation on non-synthetic 800x450 sources, resolution mismatch invalidation, insufficient points handling |
| `tests/unit/test_motion_estimator.py` | 5/10/15/20 m/s accuracy, approaching/receding/lateral/stationary direction, bbox jitter & missed detections, unstable/uncalibrated/low-cal/resolution-mismatch/insufficient-history guards |
| `tests/integration/test_scenario_pipeline.py` | End-to-end Scenarios A, B, and C through `RiskEngine` |
| `tests/integration/test_event_logging.py` | `EventStore` JSONL persistence, CSV export, and JSON export with `inputs_snapshot` |
| `tests/integration/test_video_pipeline_e2e.py` | End-to-end `Detector -> Tracker -> Calibration -> MotionEstimator -> RiskEngine` across calibrated synthetic, uncalibrated, invalid source-tag, resolution-mismatch, and static-scene inputs |

## Latest Executed Run

- **Fixture Generation:** `.\.venv\Scripts\python.exe scripts\generate_demo_video.py` -> Generated `assets/demo_video/demo_rural_approach.mp4` (`91 frames, 134368 bytes`)
- **Compilation Check:** `.\.venv\Scripts\python.exe -m compileall -q src tests app.py` -> Exit code `0`
- **Test Command:** `.\.venv\Scripts\python.exe -m pytest tests -v`
- **Result:** `72 passed in 25.36s` (`0 failed`, `0 skipped`, `0 errors`)
- **Dashboard Health Check:** `.\.venv\Scripts\python.exe -m streamlit run app.py --server.headless true --server.port 8501` -> `http://localhost:8501/_stcore/health` returned `200 ok`
