# Risk & Physics Model Specification

## 1. Stopping Sight Distance (SI Units)

$$SSD = v \cdot t_{\text{reaction}} + \frac{v^2}{2 \cdot a_{\text{braking}}}, \quad a_{\text{braking}} = f \cdot g$$

- $v$: speed in $\text{m/s}$ ($1\,\text{m/s} = 3.6\,\text{km/h}$)
- $t_{\text{reaction}}$: assumed driver reaction time in $\text{s}$
- $f$: assumed effective tire-road friction coefficient
- $g = 9.81\,\text{m/s}^2$

## 2. Model-Based Advisory Speed

Given effective sight distance $D = \max(0, \text{usable\_sight\_distance} - \text{extra\_safety\_margin})$ (where narrow shared-lane roads with `road_width_m < 5.5` conservatively halve `available_sight_distance_m` so both opposing vehicles can stop):

$$v_{\text{adv}} = -a \cdot t + \sqrt{(a \cdot t)^2 + 2 \cdot a \cdot D}$$

Displayed as a **model-based advisory speed**, never as a legal speed limit or guaranteed safe speed.

## 3. Temporal Conflict Prediction

For each approaching vehicle with valid, fresh position and speed toward `conflict_point_m`:

$$\text{ETA} = \frac{d_{\text{conflict}}}{v}$$

Conservative arrival intervals $[\text{ETA}_{\min}, \text{ETA}_{\max}]$ incorporate `speed_uncertainty_mps` and vehicle occupancy buffer. Overlapping intervals classify as `POTENTIAL_CONFLICT` or `HIGH_CONCERN` (when stopping margin is low or visibility is reduced). This is a temporal conflict indicator, not a crash probability.

## 4. Fail-Safe State Machine

States: `NORMAL_MONITORING`, `SLOW_NOW`, `CONFLICT_RISK`, `HIGH_RISK`, `DATA_UNCERTAIN`, `SYSTEM_FAULT`.
- No green "guaranteed safe" state exists.
- `HIGH_RISK` and `SYSTEM_FAULT` escalate immediately without hysteresis delay.
- Invalid calibration, unstable tracks, or stale/offline Node B trigger `DATA_UNCERTAIN`.
