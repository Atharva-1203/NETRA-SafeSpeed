# NETRA-SafeSpeed Architecture

## Data Flow

```text
VideoSource (File / Webcam / Synthetic)
  -> Detector (OpenCV MOG2 fallback / Optional Ultralytics YOLO)
  -> SimpleTracker (IoU + Centroid, stale expiry, jump filter)
  -> SceneCalibration (4-point planar homography, resolution check)
  -> MotionEstimator (Sliding-window regression in SI units)
  -> RiskEngine (StoppingDistance + AdvisorySpeed + ConflictPredictor)
  -> SafetyStateMachine (Hysteresis + immediate HIGH_RISK / fail-safe)
  -> EventStore (In-memory + JSONL + CSV/JSON export)
  -> Streamlit Dashboard (app.py)
```

Parallel two-node simulation path:

```text
ScenarioConfig (YAML)
  -> SimulatedNode A & B -> HazardMessage
  -> CommunicationSimulator (seeded latency, loss, duplicates, reordering)
  -> MessageFreshnessValidator (schema, dedup, TTL, heartbeat timeout)
  -> RiskEngine -> SafetyStateMachine -> Dashboard
```

## Module Boundaries

- `src/netra/safety/`: Pure deterministic physics and risk logic; zero UI or OpenCV dependencies.
- `src/netra/simulation/`: Transport-independent `HazardMessage`, node models, and channel simulator.
- `src/netra/perception/` & `src/netra/video/`: Video sources, detector adapters, tracker, and overlays.
- `src/netra/calibration/` & `src/netra/motion/`: Planar homography and confidence-aware speed estimation.
- `src/netra/storage/`: Local event store and CSV/JSON exporters.
- `src/netra/dashboard/` & `app.py`: Thin Streamlit UI consuming normalized models.
