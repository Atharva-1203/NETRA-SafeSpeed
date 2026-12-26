"""Physics-informed stopping sight distance (SSD) calculation in SI units."""

from __future__ import annotations

import math

from netra.safety.models import StoppingDistanceResult, StoppingMarginState

GRAVITY_MPS2 = 9.81
KMH_PER_MPS = 3.6


def mps_to_kmh(speed_mps: float) -> float:
    """Convert metres per second to kilometres per hour."""
    return speed_mps * KMH_PER_MPS


def kmh_to_mps(speed_kmh: float) -> float:
    """Convert kilometres per hour to metres per second."""
    return speed_kmh / KMH_PER_MPS


def effective_deceleration_mps2(friction_coefficient: float, gravity_mps2: float = GRAVITY_MPS2) -> float:
    """Compute level-road effective braking deceleration a = f * g (m/s^2)."""
    if not math.isfinite(friction_coefficient) or friction_coefficient <= 0:
        raise ValueError("friction_coefficient must be a positive finite number.")
    if not math.isfinite(gravity_mps2) or gravity_mps2 <= 0:
        raise ValueError("gravity_mps2 must be a positive finite number.")
    return friction_coefficient * gravity_mps2


def calculate_stopping_distance(
    speed_mps: float | None,
    reaction_time_s: float,
    friction_coefficient: float,
    available_sight_distance_m: float,
    low_margin_threshold_m: float = 10.0,
    braking_deceleration_mps2: float | None = None,
) -> StoppingDistanceResult:
    """Calculate stopping sight distance using SI units: SSD = v*t + v^2/(2*a).

    Args:
        speed_mps: Vehicle speed in m/s (None if unavailable).
        reaction_time_s: Driver reaction time in seconds (> 0).
        friction_coefficient: Assumed tire-road friction coefficient (> 0).
        available_sight_distance_m: Available sight distance in metres (> 0).
        low_margin_threshold_m: Margin threshold below which MARGIN_LOW triggers (>= 0).
        braking_deceleration_mps2: Optional explicit deceleration (m/s^2); overrides f*g.

    Returns:
        StoppingDistanceResult with components, margin, and margin state.
    """
    if not math.isfinite(available_sight_distance_m) or available_sight_distance_m <= 0:
        raise ValueError("available_sight_distance_m must be > 0.")
    if not math.isfinite(reaction_time_s) or reaction_time_s < 0:
        raise ValueError("reaction_time_s must be >= 0.")
    if not math.isfinite(low_margin_threshold_m) or low_margin_threshold_m < 0:
        raise ValueError("low_margin_threshold_m must be >= 0.")

    if braking_deceleration_mps2 is not None:
        if not math.isfinite(braking_deceleration_mps2) or braking_deceleration_mps2 <= 0:
            raise ValueError("braking_deceleration_mps2 must be > 0.")
        decel = braking_deceleration_mps2
    else:
        decel = effective_deceleration_mps2(friction_coefficient)

    if speed_mps is None or not math.isfinite(speed_mps):
        return StoppingDistanceResult(
            speed_mps=None,
            speed_kmh=None,
            reaction_distance_m=None,
            braking_distance_m=None,
            stopping_distance_m=None,
            available_sight_distance_m=available_sight_distance_m,
            stopping_margin_m=None,
            braking_deceleration_mps2=decel,
            state=StoppingMarginState.UNAVAILABLE,
            note="Speed estimate is unavailable; stopping distance cannot be computed.",
        )

    if speed_mps < 0:
        raise ValueError("speed_mps must be >= 0.")

    reaction_dist = speed_mps * reaction_time_s
    braking_dist = (speed_mps ** 2) / (2.0 * decel)
    ssd = reaction_dist + braking_dist
    margin = available_sight_distance_m - ssd

    if margin < 0:
        state = StoppingMarginState.STOPPING_DISTANCE_EXCEEDS_SIGHT
        note = "Estimated stopping distance exceeds configured available sight distance."
    elif margin < low_margin_threshold_m:
        state = StoppingMarginState.MARGIN_LOW
        note = (
            f"Stopping margin ({margin:.1f} m) is below configured low-margin "
            f"threshold ({low_margin_threshold_m:.1f} m)."
        )
    else:
        state = StoppingMarginState.MARGIN_ADEQUATE
        note = (
            f"Estimated stopping distance is within available sight distance by "
            f"{margin:.1f} m (model estimate only; not a safety guarantee)."
        )

    return StoppingDistanceResult(
        speed_mps=speed_mps,
        speed_kmh=mps_to_kmh(speed_mps),
        reaction_distance_m=reaction_dist,
        braking_distance_m=braking_dist,
        stopping_distance_m=ssd,
        available_sight_distance_m=available_sight_distance_m,
        stopping_margin_m=margin,
        braking_deceleration_mps2=decel,
        state=state,
        note=note,
    )
