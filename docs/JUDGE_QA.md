# NETRA-SafeSpeed — Judge Question Bank (26 Q&A)

1. **What is genuinely innovative about NETRA-SafeSpeed?**  
   Instead of a binary "vehicle detected" blinker, it combines stopping-distance physics, 1D temporal conflict-window overlap, source-isolated calibration, and fail-safe communication handling in one explainable pipeline where every alert preserves its `inputs_snapshot`.

2. **How is this different from ordinary speed detection?**  
   Ordinary speed detection only outputs a number (`km/h`). NETRA-SafeSpeed evaluates whether that speed is excessive *relative to the road's available sight distance, road width, friction, and opposing arrival windows*—and refuses to output `km/h` at all when uncalibrated.

3. **Why use stopping distance instead of a fixed speed threshold?**  
   A fixed speed limit ignores sight distance, reaction time, friction, and shared-lane geometry. Comparing $SSD = v \cdot t + v^2 / (2 f g)$ against usable sight distance provides a transparent, physics-informed margin.

4. **Why use ETA intervals instead of a single ETA number?**  
   Speed estimates have uncertainty and vehicles have physical length. Using conservative intervals $[\text{ETA}_{\min}, \text{ETA}_{\max}]$ avoids false precision and catches near-simultaneous arrivals at a conflict point.

5. **Is this AI?**  
   It is primarily a deterministic physics-and-safety engineering system (`RiskEngine`, `SafetyStateMachine`), paired with computer-vision perception (OpenCV MOG2 by default, plus an optional `UltralyticsYoloDetector` code adapter).

6. **Why OpenCV MOG2 rather than YOLO by default?**  
   MOG2 runs offline with zero external model weights, zero license/download blockers, and fast CPU execution. `UltralyticsYoloDetector` is implemented behind the same `BaseDetector` interface for future GPU/edge use.

7. **What happens when the camera misses a vehicle or briefly occludes it?**  
   `SimpleTracker` retains tracks briefly (`stale_timeout_s`) without overwriting `last_seen_timestamp_s`, and `run_video_pipeline()` excludes any track with `missed_frames > 0` or `obs_age_s > 0.25 s` from physics calculations—never treating stale data as fresh.

8. **How is uncertainty handled across the system?**  
   Uncalibrated frames, `LOW` calibration quality, stale/lateral/unstable tracks, or offline/expired Node B messages downgrade the state to `DATA_UNCERTAIN` and reduce composite confidence.

9. **Is this safe to deploy on real roads right now?**  
   **No.** It is a software-first hackathon proof of concept—not a certified traffic-control device, not field-validated, and not for autonomous vehicle or barrier control.

10. **Has it been field-tested?**  
    No. All verification so far is via automated unit/integration tests (`72 passed`), synthetic road scenes, and software-simulated node communication.

11. **How will physical hardware be built later?**  
    As documented in `docs/HARDWARE_ROADMAP.md` (proposed only), each roadside node would use an ESP32-S3 MCU, a 24 GHz radar sensor (plus optional camera), ESP-NOW/LoRa radio carrying `HazardMessage`, solar/LiFePO4 power, and an amber LED matrix sign.

12. **How will the system scale to different rural road geometries?**  
    Road parameters (`available_sight_distance_m`, `road_width_m`, `conflict_point_m`, `friction_coefficient`, `reaction_time_s`) live in YAML configs (`config/`), and `HardwareSensorAdapter` plugs into the same `RiskEngine`.

13. **What are the main failure modes?**  
    Lighting/shadow noise in MOG2, non-planar road surfaces breaking flat-plane homography, camera vibration, and RF packet loss between nodes. Blank frames (`std < 5.0`) and exceptions trigger `SYSTEM_FAULT`.

14. **What is the estimated cost of a proposed hardware deployment?**  
    Illustrative BOM estimates in `docs/HARDWARE_ROADMAP.md` range roughly from ₹7,050 to ₹16,500 per roadside node (ESP32-S3, 24 GHz radar, optional camera, LED display, solar/LiFePO4, IP65 enclosure)—explicitly noted as illustrative ranges, not vendor quotes.

15. **What are the next validation steps?**  
    Bench-testing ESP32 + 24 GHz radar `HazardMessage` exchange, closed-track speed benchmarking against reference GPS/radar, and weather/night reliability trials.

16. **What evidence supports the reported speed accuracy?**  
    End-to-end synthetic video tests (`test_e2e_synthetic_video_ground_truth_speed_accuracy`) verify median speed estimates within `<= 1.0 m/s` across `5, 10, 12, 16, and 20 m/s`. Real-world camera accuracy is not yet validated.

17. **How does the model handle weather, darkness, and road geometry?**  
    `RoadContext` supports configurable `visibility_condition` (`daylight_clear`, `dusk_reduced`, `fog_low_visibility`), `friction_coefficient`, and `road_width_m` (halving sight distance on narrow `< 5.5 m` roads). Road grade/slope is not yet modeled.

18. **Why is there no green "SAFE" light?**  
    Because absence of a detected hazard is not proof the road is safe (a sensor could be occluded or a vehicle uncalibrated). `NORMAL_MONITORING` is neutral slate-blue and explicitly disclaims safety guarantees.

19. **What happens if a stopped vehicle is sitting inside a blind curve?**  
    `RiskEngine` checks `oncoming_present` for valid opposing vehicles inside `[hazard_zone_start_m, hazard_zone_end_m]`, raising `CONFLICT_RISK` or `HIGH_RISK` even when the stopped vehicle's speed is `0.0`.

20. **How do you prevent an uncalibrated `800x450` video from using the synthetic calibration?**  
    `SceneCalibration` includes `source_tag` (`synthetic_road_scene`), and `validate_calibration_for_frame()` rejects it on `bundled_demo_clip`, `local_video`, or `webcam` even at `800x450`.

21. **How do you prevent someone from labeling a bad homography as `HIGH` quality?**  
    `build_homography_calibration()` checks finite/distinct/non-collinear points and computes world-plane reprojection RMSE, downgrading `HIGH` → `MEDIUM` if RMSE `> 0.5 m` and rejecting as `INVALID` if RMSE `> 2.0 m`.

22. **Does Video Perception mode do two-vehicle conflict prediction?**  
    No—Video mode is explicitly scoped to **single-vehicle** stopping-distance and advisory-speed risk (`opposing_vehicle=None`). Cooperative two-vehicle conflict prediction is demonstrated in **Scenario Simulation** mode.

23. **Why does Scenario B end in `NORMAL_MONITORING` at `t = 12.0 s`?**  
    Because by `t = 12.0 s`, both vehicles have passed each other and exited the hazard zone, so the warning clears. The active `CONFLICT_RISK` occurs around `t = 4.0 s – 6.5 s`.

24. **Why does Scenario C start in `HIGH_RISK` before `DATA_UNCERTAIN`?**  
    Because it models an initially hazardous opposing-vehicle approach under reduced dusk visibility, then demonstrates that losing Node B at `t = 3.0 s` forces a fail-safe transition to `DATA_UNCERTAIN`.

25. **How is privacy handled?**  
    Processing is 100% local-first with no cloud uploads, and CSV/JSON event exports contain numeric metrics and snapshots—no raw frames, faces, or license plates.

26. **Can the system control traffic barriers or vehicle brakes?**  
    No. By design (Section 2.4 non-goals), NETRA-SafeSpeed is strictly advisory/decision-support and never issues autonomous control commands.
