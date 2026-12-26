# NETRA-SafeSpeed — Submission Narrative

**1. Project Title & Tagline**  
**NETRA-SafeSpeed** — *Networked Early Threat Recognition & Road-risk Advisory: Physics-Informed, Uncertainty-Aware Speed & Conflict Advisory for Rural Roads and Highways.*

**2. Executive Summary**  
NETRA-SafeSpeed is a software-first hackathon proof of concept developed for the IIT Madras Road Safety Hackathon 2027. Rather than building another binary "vehicle detected" warning light or assuming uncalibrated video yields accurate speeds, NETRA-SafeSpeed combines configurable road geometry, calibration-aware motion estimation, SI-unit stopping-distance physics, 1D temporal conflict-window prediction, and a fail-safe safety state machine into an explainable local dashboard—paired with a software-simulated two-node roadside communication network.

**3. Problem Statement**  
On rural roads and highways, constrained sight distance and road geometry can create situations where approach speed and the timing of opposing traffic matter as much as the presence of a vehicle. NETRA-SafeSpeed explores a low-cost, roadside-compatible risk advisory approach that combines video-based motion observations, stopping-distance modelling, and time-to-conflict estimation to identify potentially hazardous approach conditions.

**4. Target Users & Stakeholders**  
- **Road-safety engineers & researchers:** Inspect assumptions, tune sight distance/friction/reaction parameters, and export structured event logs.  
- **Public-sector highway & rural-road authorities:** Evaluate a transparent, hardware-independent decision-support concept for blind curves, narrow bridges, and hidden junctions.  
- **Hackathon evaluators & embedded-system teams:** Review a working, test-verified software core ready for future radar/ESP32 adapter integration.

**5. Specific Road Safety Problem Addressed**  
Rural two-lane roads, blind curves, crests, narrow shared-lane sections (`< 5.5 m`), and temporary work zones often lack active traffic control. Drivers approaching these zones cannot see opposing or stopped vehicles beyond the curve, and static speed-limit signs do not reflect whether a driver's current approach speed allows stopping within the available sight distance.

**6. Existing Solution Limitations**  
- **Static signage:** Ignores actual approach speed, visibility, and opposing traffic.  
- **Simple presence detectors ("vehicle ahead" blinkers):** Do not distinguish a slow, safely spaced vehicle from an overspeeding vehicle whose stopping distance exceeds sight distance.  
- **Uncalibrated camera speed claims:** Treating raw pixel motion as `km/h` produces severe perspective errors.  
- **Silent failure modes:** Many prototypes show an "all clear" green state even when a sensor or communication link has failed.

**7. Proposed NETRA-SafeSpeed Solution**  
NETRA-SafeSpeed separates perception, physics, conflict prediction, communication health, and UI into modular Python components (`src/netra/`). It computes model-based advisory speeds, compares estimated stopping distance against usable sight distance, checks temporal arrival overlap at a conflict point, and enforces fail-safe states (`DATA_UNCERTAIN`, `SYSTEM_FAULT`) whenever data is missing, uncalibrated, stale, or offline.

**8. Core Innovation & Differentiation**  
- **Physics + Conflict + Uncertainty:** Combines stopping-distance margin with 1D ETA-interval overlap and explicit data-quality flags.  
- **No "Guaranteed Safe" State:** The state machine never displays a green safe signal; `NORMAL_MONITORING` explicitly means no trigger was observed from available data.  
- **Explainable Decisions:** Every `RiskResult` stores plain-language `reasons`, `data_quality_flags`, and a JSON `inputs_snapshot`.  
- **Honest Calibration Isolation:** Default synthetic calibration is locked to `synthetic_road_scene` via `source_tag` and never applied to arbitrary `800x450` videos.

**9. Detailed Technical Explanation**  
The codebase is organized into independent packages: `config/` (YAML scenario loader), `video/` (sources, overlays, `run_video_pipeline()`), `perception/` (OpenCV MOG2 fallback + optional Ultralytics YOLO adapter + `SimpleTracker`), `calibration/` (planar homography + RMSE validation), `motion/` (sliding-window regression in SI units), `safety/` (SSD, advisory speed, conflict predictor, risk engine, state machine), `simulation/` (`HazardMessage`, `SimulatedNode`, `CommunicationSimulator`, `MessageFreshnessValidator`), `storage/` (`EventStore`, CSV/JSON export), and `dashboard/` (`app.py`).

**10. System Workflow**  
In **Video Perception** mode (single-vehicle SSD/advisory scope): `VideoSource` → `Detector` → `SimpleTracker` (with `max_observation_age_s = 0.25 s`) → `SceneCalibration` → `MotionEstimator` → `RiskEngine` → `SafetyStateMachine` → `Dashboard` / `EventStore`.  
In **Scenario Simulation** mode (cooperative two-node scope): `ScenarioConfig` → `Node A` & `Node B` → `HazardMessage` → `CommunicationSimulator` → `MessageFreshnessValidator` → `RiskEngine` → `SafetyStateMachine` → `Dashboard`.

**11. Physics-Informed Stopping-Distance Model**  
All internal calculations use SI units:  
$$SSD = v \cdot t_{\text{reaction}} + \frac{v^2}{2 \cdot a_{\text{braking}}}, \quad a_{\text{braking}} = f \cdot g \quad (g = 9.81\,\text{m/s}^2)$$  
Model-based advisory speed inverts this for $D = \max(0, \text{usable\_sight\_distance} - \text{extra\_safety\_margin})$:  
$$v_{\text{adv}} = -a \cdot t + \sqrt{(a \cdot t)^2 + 2 \cdot a \cdot D}$$  
On narrow shared-lane roads (`road_width_m < 5.5`), `usable_sight_distance` conservatively halves `available_sight_distance_m` so both opposing drivers have stopping room.

**12. Video-Based Motion Estimation**  
`MotionEstimator` projects bottom-center ground points through a validated 4-point homography onto `road_axis_world`, fits linear regression over a sliding window, and computes longitudinal speed and direction (`+1`, `-1`, or `None`). Tracks that are uncalibrated, `LOW` quality, resolution-mismatched, stale, unstable, stationary, or lateral-dominant are marked `SPEED/DIRECTION UNCERTAIN` and never produce fabricated `km/h`.

**13. Temporal Conflict-Window Prediction**  
For opposing vehicles moving toward `conflict_point_m`, `predict_conflict()` computes conservative arrival intervals $[\text{ETA}_{\min}, \text{ETA}_{\max}]$ incorporating `speed_uncertainty_mps` and vehicle occupancy length. Overlapping intervals classify as `POTENTIAL_CONFLICT` or `HIGH_CONCERN` (under low stopping margin or reduced visibility). Stopped or closing opposing vehicles inside the hazard zone are also flagged so a stopped hazard (`speed = 0`) is never ignored.

**14. Explainable Risk States & Uncertainty**  
Six states: `NORMAL_MONITORING`, `SLOW_NOW`, `CONFLICT_RISK`, `HIGH_RISK`, `DATA_UNCERTAIN`, `SYSTEM_FAULT`. `SafetyStateMachine` applies entry/exit hysteresis to prevent flickering while escalating `HIGH_RISK`, `SYSTEM_FAULT`, and fail-safe `DATA_UNCERTAIN` transitions without delay.

**15. Simulated Cooperative Roadside Nodes**  
`CommunicationSimulator` models seeded latency, packet loss, duplicates, and out-of-order delivery with chronological `receive_due()` ordering. `MessageFreshnessValidator` enforces schema validation, sequence deduplication, TTL expiry, future-timestamp skew rejection (`0.5 s`), and heartbeat timeout (`OFFLINE`), while `scenarios.py` extrapolates Node B position over message delay when online.

**16. Demonstrated Results & Test Evidence**  
- `.\.venv\Scripts\python.exe -m pytest tests -v` → **72 passed in 25.36s** (`0 failed`, `0 skipped`, `0 errors`).  
- `.\.venv\Scripts\python.exe -m compileall -q src tests app.py` → Exit code `0`.  
- End-to-end synthetic video ground-truth tests at `5, 10, 12, 16, 20 m/s` pass within `<= 1.0 m/s` median error.  
- Streamlit dashboard verified live at `http://localhost:8501` (`/_stcore/health` → `200 ok`).

**17. Potential Impact**  
By shifting roadside warnings from binary presence detection to context-aware stopping-distance and conflict-window advisories with explicit fault handling, the architecture provides a transparent foundation for reducing overspeeding and blind-curve conflicts once validated with physical sensors. No unverified crash-reduction percentages are claimed.

**18. Deployment Scalability**  
Road geometry, sight distance, friction, reaction time, and channel parameters are externalized in YAML (`config/`), allowing rapid adaptation to diverse rural blackspots without modifying core code. The `HardwareSensorAdapter` boundary allows swapping OpenCV MOG2 for 24 GHz radar or edge AI detectors without changing `RiskEngine`.

**19. Proposed Hardware Implementation Roadmap** *(Proposed only; not built or field-tested)*  
Future roadside nodes pair an **ESP32-S3** MCU with a **24 GHz Doppler/FMCW radar** (preferred over camera-only for all-weather radial speed), optional low-power camera, **ESP-NOW / LoRa** wireless transport carrying `HazardMessage`, solar + LiFePO4 power, and an amber LED matrix warning sign (`docs/HARDWARE_ROADMAP.md`).

**20. Validation & Field-Testing Plan**  
1. **Bench testing:** Validate ESP32 + radar + RF packet loss/latency using `HazardMessage` replay.  
2. **Closed-track trials:** Benchmark radar/camera speed estimates against reference GPS/radar across day, dusk, rain, and dust.  
3. **Human-factors & authority review:** Evaluate driver comprehension of roadside advisory signs before any public-road pilot.

**21. Current Limitations**  
- Level-road SSD model excludes grade, ABS, tire/brake wear, and load variation.  
- Video mode is single-vehicle SSD/advisory only and uses OpenCV MOG2 by default (`ultralytics` is a code-level optional adapter).  
- Webcam mode is finite capture/replay; custom homography is programmatic; Node A/B communication and hardware are simulated/proposed only.

**22. Future Development**  
Integrate 24 GHz radar hardware adapter, add interactive 4-point calibration UI in Streamlit, support multi-vehicle camera conflict tracking, and conduct closed-track validation.

**23. Conclusion**  
NETRA-SafeSpeed delivers a reproducible, rigorously tested, and honest software proof of concept—combining physics-based speed advisory, temporal conflict prediction, and fail-safe uncertainty handling as a credible stepping stone toward low-cost rural road-safety deployments.
