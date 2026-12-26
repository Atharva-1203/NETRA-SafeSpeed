"""Explainable, deterministic risk engine combining physics, conflict, and data health."""

from __future__ import annotations

from dataclasses import dataclass, field

from netra.safety.advisory_speed import calculate_advisory_speed
from netra.safety.conflict_predictor import VehicleApproachInput, predict_conflict
from netra.safety.models import (
    ConflictCategory,
    RiskResult,
    RoadContext,
    SafetyState,
    StoppingMarginState,
)
from netra.safety.stopping_distance import calculate_stopping_distance, mps_to_kmh


@dataclass(frozen=True)
class RiskEvaluationInput:
    """Normalized inputs for a single deterministic risk-engine evaluation."""

    timestamp_s: float
    road_context: RoadContext
    primary_vehicle: VehicleApproachInput | None = None
    opposing_vehicle: VehicleApproachInput | None = None
    calibration_valid: bool = True
    calibration_quality: str = "HIGH"
    perception_confidence: float = 1.0
    require_node_b: bool = False
    node_b_healthy: bool = True
    node_b_status_note: str | None = None
    system_fault: bool = False
    system_fault_reason: str | None = None
    extra_quality_flags: list[str] = field(default_factory=list)


def evaluate_risk(inp: RiskEvaluationInput) -> RiskResult:
    """Evaluate advisory risk state deterministically with full explanation and snapshot."""
    ctx = inp.road_context
    flags: list[str] = list(inp.extra_quality_flags)
    reasons: list[str] = []

    # Narrow road (< 5.5 m): shared lane means both opposing drivers may need to stop,
    # so use half the configured sight distance conservatively.
    shared_lane = ctx.road_width_m is not None and ctx.road_width_m < 5.5
    usable_sight_m = ctx.available_sight_distance_m / (2.0 if shared_lane else 1.0)
    if shared_lane:
        flags.append("SHARED_LANE_HALF_SIGHT_DISTANCE")

    advisory = calculate_advisory_speed(
        available_sight_distance_m=usable_sight_m,
        reaction_time_s=ctx.reaction_time_s,
        friction_coefficient=ctx.friction_coefficient,
        extra_safety_margin_m=ctx.extra_safety_margin_m,
    )
    advisory_kmh = advisory.advisory_speed_kmh

    snapshot = {
        "timestamp_s": inp.timestamp_s,
        "scenario_id": ctx.scenario_id,
        "available_sight_distance_m": ctx.available_sight_distance_m,
        "reaction_time_s": ctx.reaction_time_s,
        "friction_coefficient": ctx.friction_coefficient,
        "extra_safety_margin_m": ctx.extra_safety_margin_m,
        "conflict_point_m": ctx.conflict_point_m,
        "calibration_valid": inp.calibration_valid,
        "calibration_quality": inp.calibration_quality,
        "require_node_b": inp.require_node_b,
        "node_b_healthy": inp.node_b_healthy,
        "primary_vehicle": (
            {
                "track_id": inp.primary_vehicle.track_id,
                "position_m": inp.primary_vehicle.position_m,
                "speed_mps": inp.primary_vehicle.speed_mps,
                "direction": inp.primary_vehicle.direction,
                "is_valid": inp.primary_vehicle.is_valid,
                "is_stale": inp.primary_vehicle.is_stale,
            }
            if inp.primary_vehicle is not None
            else None
        ),
        "opposing_vehicle": (
            {
                "track_id": inp.opposing_vehicle.track_id,
                "position_m": inp.opposing_vehicle.position_m,
                "speed_mps": inp.opposing_vehicle.speed_mps,
                "direction": inp.opposing_vehicle.direction,
                "is_valid": inp.opposing_vehicle.is_valid,
                "is_stale": inp.opposing_vehicle.is_stale,
            }
            if inp.opposing_vehicle is not None
            else None
        ),
    }

    if inp.system_fault:
        reasons.append(inp.system_fault_reason or "System processing or configuration fault.")
        flags.append("SYSTEM_FAULT")
        return RiskResult(
            timestamp_s=inp.timestamp_s,
            track_id=inp.primary_vehicle.track_id if inp.primary_vehicle else None,
            state=SafetyState.SYSTEM_FAULT,
            available_sight_distance_m=ctx.available_sight_distance_m,
            advisory_speed_kmh=advisory_kmh,
            confidence=0.0,
            reasons=reasons,
            data_quality_flags=flags,
            inputs_snapshot=snapshot,
        )

    # Check calibration and primary vehicle validity (LOW and INVALID cannot support physics alerts)
    cal_quality_invalid = inp.calibration_quality in ("LOW", "INVALID")
    effective_cal_valid = inp.calibration_valid and not cal_quality_invalid
    if not effective_cal_valid:
        flags.append("CALIBRATION_INVALID")
        reasons.append(
            f"Alert downgraded to DATA_UNCERTAIN because calibration is invalid or low quality ({inp.calibration_quality})."
        )

    if inp.calibration_quality == "MEDIUM":
        flags.append("CALIBRATION_APPROXIMATE")

    primary_speed_mps: float | None = None
    primary_speed_kmh: float | None = None
    if inp.primary_vehicle is None:
        flags.append("NO_PRIMARY_VEHICLE")
    elif not inp.primary_vehicle.is_valid or inp.primary_vehicle.is_stale:
        flags.append("PRIMARY_MOTION_UNCERTAIN")
        reasons.append("Primary vehicle motion estimate is invalid or stale.")
    elif effective_cal_valid and inp.primary_vehicle.speed_mps is not None:
        primary_speed_mps = inp.primary_vehicle.speed_mps
        primary_speed_kmh = mps_to_kmh(primary_speed_mps)

    # Stopping distance calculation (only when calibration & speed are valid)
    ssd_res = calculate_stopping_distance(
        speed_mps=primary_speed_mps,
        reaction_time_s=ctx.reaction_time_s,
        friction_coefficient=ctx.friction_coefficient,
        available_sight_distance_m=usable_sight_m,
        low_margin_threshold_m=ctx.low_margin_threshold_m,
    )

    # Node B / opposing communication health check
    if inp.require_node_b and not inp.node_b_healthy:
        flags.append("NODE_B_UNHEALTHY_OR_STALE")
        reasons.append(
            inp.node_b_status_note
            or "Second-node message is stale or node is offline; conflict estimate is incomplete."
        )

    # Conflict prediction (only meaningful when opposing vehicle is present and Node B is healthy)
    conflict_res = None
    if inp.opposing_vehicle is not None and (not inp.require_node_b or inp.node_b_healthy):
        conflict_res = predict_conflict(
            vehicle_a=inp.primary_vehicle if effective_cal_valid else None,
            vehicle_b=inp.opposing_vehicle,
            road_context=ctx,
            stopping_margin_state=ssd_res.state,
        )

    # An oncoming/stopped vehicle inside the hazard zone or closing on conflict point
    # remains a hazard even when speed=0 or ETA windows do not overlap.
    opp = inp.opposing_vehicle
    oncoming_present = False
    if (
        opp is not None
        and opp.is_valid
        and not opp.is_stale
        and opp.position_m is not None
        and (not inp.require_node_b or inp.node_b_healthy)
    ):
        in_zone = ctx.hazard_zone_start_m <= opp.position_m <= ctx.hazard_zone_end_m
        closing = (
            ctx.conflict_point_m is not None
            and opp.direction is not None
            and (opp.speed_mps or 0.0) > 0.1
            and (ctx.conflict_point_m - opp.position_m) * opp.direction > 0
        )
        oncoming_present = in_zone or closing
    if oncoming_present:
        reasons.append("Oncoming or stopped vehicle detected inside/approaching the hazard zone.")

    # Determine advisory exceedance
    speed_exceeds_advisory = False
    significant_exceedance = False
    if (
        primary_speed_kmh is not None
        and advisory_kmh is not None
        and primary_speed_kmh > advisory_kmh + ctx.advisory_exceedance_threshold_kmh
    ):
        speed_exceeds_advisory = True
        reasons.append(
            f"Vehicle speed ({primary_speed_kmh:.1f} km/h) is above the model-based "
            f"advisory speed ({advisory_kmh:.1f} km/h) for this scenario."
        )
        if primary_speed_kmh > advisory_kmh + 2.0 * ctx.advisory_exceedance_threshold_kmh:
            significant_exceedance = True

    if ssd_res.state == StoppingMarginState.STOPPING_DISTANCE_EXCEEDS_SIGHT:
        reasons.append("Estimated stopping distance exceeds configured available sight distance.")
    elif ssd_res.state == StoppingMarginState.MARGIN_LOW:
        reasons.append(ssd_res.note)

    if conflict_res is not None and conflict_res.category in (
        ConflictCategory.POTENTIAL_CONFLICT,
        ConflictCategory.HIGH_CONCERN,
    ):
        reasons.append(conflict_res.reason)

    # Clear primary-vehicle speed/SSD warning once vehicle has exited the hazard zone
    pv = inp.primary_vehicle
    passed = (
        pv is not None
        and pv.position_m is not None
        and (
            (pv.direction == 1 and pv.position_m > ctx.hazard_zone_end_m)
            or (pv.direction == -1 and pv.position_m < ctx.hazard_zone_start_m)
        )
    )

    # Fail-safe state resolution
    has_conflict = conflict_res is not None and conflict_res.category in (
        ConflictCategory.POTENTIAL_CONFLICT,
        ConflictCategory.HIGH_CONCERN,
    )
    has_high_concern_conflict = (
        conflict_res is not None and conflict_res.category == ConflictCategory.HIGH_CONCERN
    )
    insufficient_ssd = (
        not passed and ssd_res.state == StoppingMarginState.STOPPING_DISTANCE_EXCEEDS_SIGHT
    )
    low_margin = not passed and ssd_res.state == StoppingMarginState.MARGIN_LOW

    # Confidence calculation
    confidence = max(0.0, min(1.0, inp.perception_confidence))
    if not effective_cal_valid:
        confidence = min(confidence, 0.25)
    elif inp.calibration_quality == "MEDIUM":
        confidence = min(confidence, 0.75)
    if inp.require_node_b and not inp.node_b_healthy:
        confidence = min(confidence, 0.35)
    if primary_speed_mps is None:
        confidence = min(confidence, 0.4)

    # Priority order:
    # 1. HIGH_RISK (never suppress high risk if valid physics/conflict triggers it)
    # 2. DATA_UNCERTAIN if calibration invalid/low or required node B unhealthy or primary motion uncertain
    # 3. CONFLICT_RISK
    # 4. SLOW_NOW
    # 5. NORMAL_MONITORING (only when data is valid and no trigger observed)
    if (
        (insufficient_ssd and (has_conflict or oncoming_present or significant_exceedance))
        or has_high_concern_conflict
        or (insufficient_ssd and ctx.visibility_condition != "daylight_clear")
    ):
        state = SafetyState.HIGH_RISK
    elif not effective_cal_valid or (inp.require_node_b and not inp.node_b_healthy):
        state = SafetyState.DATA_UNCERTAIN
    elif "NO_FRESH_VALID_TRACK" in flags:
        state = SafetyState.DATA_UNCERTAIN
    elif inp.primary_vehicle is not None and primary_speed_mps is None:
        state = SafetyState.DATA_UNCERTAIN
    elif has_conflict or oncoming_present:
        state = SafetyState.CONFLICT_RISK
    elif insufficient_ssd or low_margin or (speed_exceeds_advisory and not passed):
        state = SafetyState.SLOW_NOW
    else:
        state = SafetyState.NORMAL_MONITORING
        if not reasons:
            reasons.append(
                "No risk trigger observed from available data (monitoring active; not a safety guarantee)."
            )

    eta_primary = conflict_res.vehicle_a_eta_s if conflict_res else None
    conflict_cat = conflict_res.category.value if conflict_res else None

    return RiskResult(
        timestamp_s=inp.timestamp_s,
        track_id=inp.primary_vehicle.track_id if inp.primary_vehicle else None,
        state=state,
        stopping_distance_m=ssd_res.stopping_distance_m,
        available_sight_distance_m=ctx.available_sight_distance_m,
        stopping_margin_m=ssd_res.stopping_margin_m,
        advisory_speed_kmh=advisory_kmh,
        estimated_speed_kmh=primary_speed_kmh,
        arrival_time_s=eta_primary,
        vehicle_a_eta_interval_s=conflict_res.vehicle_a_eta_interval_s if conflict_res else None,
        vehicle_b_eta_interval_s=conflict_res.vehicle_b_eta_interval_s if conflict_res else None,
        conflict_probability_or_category=conflict_cat,
        confidence=confidence,
        reasons=reasons,
        data_quality_flags=flags,
        inputs_snapshot=snapshot,
    )
