"""Temporal arrival-window conflict prediction for NETRA-SafeSpeed."""

from __future__ import annotations

from dataclasses import dataclass
import math

from netra.safety.models import (
    ConflictCategory,
    ConflictPredictionResult,
    RoadContext,
    StoppingMarginState,
)


@dataclass(frozen=True)
class VehicleApproachInput:
    """Normalized vehicle state for 1D conflict-point arrival estimation."""

    track_id: str
    position_m: float | None
    speed_mps: float | None
    direction: int | None  # +1 increasing position_m, -1 decreasing position_m
    speed_uncertainty_mps: float = 1.0
    vehicle_length_m: float = 4.5
    is_valid: bool = True
    is_stale: bool = False
    timestamp_s: float = 0.0

    def __post_init__(self) -> None:
        if self.vehicle_length_m <= 0 or not math.isfinite(self.vehicle_length_m):
            raise ValueError("vehicle_length_m must be positive and finite.")
        if self.speed_uncertainty_mps < 0 or not math.isfinite(self.speed_uncertainty_mps):
            raise ValueError("speed_uncertainty_mps must be >= 0 and finite.")
        if self.position_m is not None and not math.isfinite(self.position_m):
            raise ValueError("position_m must be finite.")
        if self.speed_mps is not None and (not math.isfinite(self.speed_mps) or self.speed_mps < 0):
            raise ValueError("speed_mps must be >= 0 and finite.")


def compute_eta_interval(
    vehicle: VehicleApproachInput,
    conflict_point_m: float,
    base_buffer_s: float = 1.0,
) -> tuple[float | None, tuple[float, float] | None, str | None]:
    """Compute ETA and conservative [ETA_min, ETA_max] interval toward conflict_point_m.

    Returns:
        (eta_s, (eta_low_s, eta_high_s), failure_reason)
    """
    if not vehicle.is_valid:
        return None, None, f"Vehicle {vehicle.track_id} motion estimate is invalid."
    if vehicle.is_stale:
        return None, None, f"Vehicle {vehicle.track_id} data is stale."
    if vehicle.position_m is None or vehicle.speed_mps is None or vehicle.direction is None:
        return None, None, f"Vehicle {vehicle.track_id} lacks position, speed, or direction."
    if vehicle.direction not in (-1, 1):
        return None, None, f"Vehicle {vehicle.track_id} has invalid direction ({vehicle.direction})."
    if vehicle.speed_mps <= 0.1:
        return None, None, f"Vehicle {vehicle.track_id} speed is near zero or non-positive."

    signed_delta = conflict_point_m - vehicle.position_m
    # Moving toward conflict point if signed_delta and direction have the same sign.
    if signed_delta == 0:
        eta = 0.0
        occupancy = vehicle.vehicle_length_m / vehicle.speed_mps
        return 0.0, (0.0, max(base_buffer_s, occupancy)), None

    if (signed_delta > 0 and vehicle.direction < 0) or (signed_delta < 0 and vehicle.direction > 0):
        return None, None, f"Vehicle {vehicle.track_id} is moving away from conflict point."

    distance = abs(signed_delta)
    eta = distance / vehicle.speed_mps

    # Conservative speed bounds: [max(0.5, v - u), v + u]
    u = max(0.0, vehicle.speed_uncertainty_mps)
    v_min = max(0.5, vehicle.speed_mps - u)
    v_max = vehicle.speed_mps + u

    occupancy_s = vehicle.vehicle_length_m / vehicle.speed_mps
    eta_low = max(0.0, (distance / v_max) - 0.5 * base_buffer_s)
    eta_high = (distance / v_min) + occupancy_s + 0.5 * base_buffer_s

    return eta, (eta_low, eta_high), None


def predict_conflict(
    vehicle_a: VehicleApproachInput | None,
    vehicle_b: VehicleApproachInput | None,
    road_context: RoadContext,
    stopping_margin_state: StoppingMarginState = StoppingMarginState.UNAVAILABLE,
    conflict_buffer_s: float = 1.0,
    max_eta_window_s: float = 30.0,
) -> ConflictPredictionResult:
    """Evaluate temporal overlap between two opposing road users at conflict_point_m."""
    if road_context.conflict_point_m is None:
        return ConflictPredictionResult(
            category=ConflictCategory.UNKNOWN,
            reason="No conflict point is configured in road context.",
        )

    if vehicle_a is None or vehicle_b is None:
        missing = "Vehicle A" if vehicle_a is None else "Vehicle B"
        return ConflictPredictionResult(
            category=ConflictCategory.UNKNOWN,
            reason=f"{missing} observation is missing; conflict estimate incomplete.",
        )

    eta_a, int_a, err_a = compute_eta_interval(
        vehicle_a, road_context.conflict_point_m, base_buffer_s=conflict_buffer_s
    )
    eta_b, int_b, err_b = compute_eta_interval(
        vehicle_b, road_context.conflict_point_m, base_buffer_s=conflict_buffer_s
    )

    if err_a is not None or err_b is not None or int_a is None or int_b is None:
        reasons = [r for r in (err_a, err_b) if r is not None]
        return ConflictPredictionResult(
            category=ConflictCategory.UNKNOWN,
            vehicle_a_eta_s=eta_a,
            vehicle_a_eta_interval_s=int_a,
            vehicle_b_eta_s=eta_b,
            vehicle_b_eta_interval_s=int_b,
            reason=" ".join(reasons) if reasons else "Insufficient motion data for conflict ETA.",
        )

    if (eta_a is not None and eta_a > max_eta_window_s) or (
        eta_b is not None and eta_b > max_eta_window_s
    ):
        return ConflictPredictionResult(
            category=ConflictCategory.NO_CONFLICT_OBSERVED,
            vehicle_a_eta_s=eta_a,
            vehicle_a_eta_interval_s=int_a,
            vehicle_b_eta_s=eta_b,
            vehicle_b_eta_interval_s=int_b,
            reason=(
                "One or both vehicles are outside the active prediction window "
                "(observation only; not proof of safety)."
            ),
        )

    overlap_start = max(int_a[0], int_b[0])
    overlap_end = min(int_a[1], int_b[1])

    if overlap_start <= overlap_end:
        constrained_geometry = (
            stopping_margin_state
            in (
                StoppingMarginState.MARGIN_LOW,
                StoppingMarginState.STOPPING_DISTANCE_EXCEEDS_SIGHT,
            )
            or road_context.visibility_condition != "daylight_clear"
        )
        category = (
            ConflictCategory.HIGH_CONCERN
            if constrained_geometry
            else ConflictCategory.POTENTIAL_CONFLICT
        )
        return ConflictPredictionResult(
            category=category,
            vehicle_a_eta_s=eta_a,
            vehicle_a_eta_interval_s=int_a,
            vehicle_b_eta_s=eta_b,
            vehicle_b_eta_interval_s=int_b,
            overlap_window_s=(overlap_start, overlap_end),
            reason=(
                f"Predicted arrival windows overlap ({overlap_start:.1f}s–{overlap_end:.1f}s) "
                f"at configured conflict point ({road_context.conflict_point_m:.0f} m)."
            ),
        )

    return ConflictPredictionResult(
        category=ConflictCategory.NO_CONFLICT_OBSERVED,
        vehicle_a_eta_s=eta_a,
        vehicle_a_eta_interval_s=int_a,
        vehicle_b_eta_s=eta_b,
        vehicle_b_eta_interval_s=int_b,
        reason=(
            "No overlapping arrival intervals observed in current window "
            "(observation only; not proof of safety)."
        ),
    )
