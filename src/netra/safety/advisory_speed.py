"""Model-based advisory speed calculation from sight-distance constraints."""

from __future__ import annotations

import math

from netra.safety.models import AdvisorySpeedResult
from netra.safety.stopping_distance import effective_deceleration_mps2, mps_to_kmh


def calculate_advisory_speed(
    available_sight_distance_m: float,
    reaction_time_s: float,
    friction_coefficient: float,
    extra_safety_margin_m: float = 0.0,
    braking_deceleration_mps2: float | None = None,
) -> AdvisorySpeedResult:
    """Invert SSD = v*t + v^2/(2*a) for D = max(0, sight - extra_safety_margin).

    Positive root: v = -a*t + sqrt((a*t)^2 + 2*a*D).

    Note:
        Returns a model-based advisory speed, not a legal speed limit or
        guaranteed safe speed.
    """
    if not math.isfinite(available_sight_distance_m) or available_sight_distance_m <= 0:
        return AdvisorySpeedResult(
            advisory_speed_mps=None,
            advisory_speed_kmh=None,
            effective_sight_distance_m=0.0,
            braking_deceleration_mps2=None,
            available=False,
            note="Invalid available_sight_distance_m; must be > 0.",
        )

    if not math.isfinite(reaction_time_s) or reaction_time_s < 0:
        return AdvisorySpeedResult(
            advisory_speed_mps=None,
            advisory_speed_kmh=None,
            effective_sight_distance_m=0.0,
            braking_deceleration_mps2=None,
            available=False,
            note="Invalid reaction_time_s; must be >= 0.",
        )

    if not math.isfinite(extra_safety_margin_m) or extra_safety_margin_m < 0:
        return AdvisorySpeedResult(
            advisory_speed_mps=None,
            advisory_speed_kmh=None,
            effective_sight_distance_m=0.0,
            braking_deceleration_mps2=None,
            available=False,
            note="Invalid extra_safety_margin_m; must be >= 0.",
        )

    try:
        if braking_deceleration_mps2 is not None:
            if not math.isfinite(braking_deceleration_mps2) or braking_deceleration_mps2 <= 0:
                raise ValueError("braking_deceleration_mps2 must be > 0.")
            decel = braking_deceleration_mps2
        else:
            decel = effective_deceleration_mps2(friction_coefficient)
    except ValueError as exc:
        return AdvisorySpeedResult(
            advisory_speed_mps=None,
            advisory_speed_kmh=None,
            effective_sight_distance_m=0.0,
            braking_deceleration_mps2=None,
            available=False,
            note=str(exc),
        )

    effective_d = max(0.0, available_sight_distance_m - extra_safety_margin_m)
    at = decel * reaction_time_s
    v_mps = -at + math.sqrt(at * at + 2.0 * decel * effective_d)

    return AdvisorySpeedResult(
        advisory_speed_mps=v_mps,
        advisory_speed_kmh=mps_to_kmh(v_mps),
        effective_sight_distance_m=effective_d,
        braking_deceleration_mps2=decel,
        available=True,
        note=(
            "Model-based advisory speed derived from level-road SSD inversion; "
            "not a legal speed limit or guaranteed safe speed."
        ),
    )
