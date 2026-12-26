# NETRA-SafeSpeed — Submission Summary & Pitch Outline

## Problem Statement
On rural roads and highways, constrained sight distance and road geometry can create situations where approach speed and the timing of opposing traffic matter as much as the presence of a vehicle. NETRA-SafeSpeed explores a low-cost, roadside-compatible risk advisory approach that combines video-based motion observations, stopping-distance modelling, and time-to-conflict estimation to identify potentially hazardous approach conditions.

## Innovation Claim
NETRA-SafeSpeed demonstrates an explainable, physics-informed advisory workflow that combines estimated approach speed, available sight distance, stopping-distance margin, and predicted conflict-arrival overlap, with simulated cooperative roadside nodes and explicit uncertainty handling.

## Pitch Deck Outline (6 Slides)
1. **Problem:** Blind curves, narrow rural sections, and unassisted speed judgements.
2. **Why Detection Alone Isn't Enough:** Knowing a car exists ≠ knowing whether it can stop within sight distance or avoid an opposing vehicle.
3. **NETRA-SafeSpeed Architecture:** Calibration-aware motion -> SI Stopping Distance & Advisory Speed -> 1D Conflict ETA -> Fail-Safe State Machine.
4. **Live Software PoC:** Three reproducible scenarios (Restricted Sight, Oncoming Conflict, Node Fault) + Video Perception + Event Export.
5. **Fail-Safe & Honesty:** No green "all clear" light; uncalibrated video never fabricates km/h; offline nodes trigger `DATA_UNCERTAIN`.
6. **Future Hardware Roadmap:** Proposed ESP32 + Radar/Camera + ESP-NOW/LoRa roadside nodes (not yet built or field-tested).
