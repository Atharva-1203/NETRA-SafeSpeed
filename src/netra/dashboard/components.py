"""Reusable Streamlit dashboard components for NETRA-SafeSpeed."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from netra.safety.models import RiskResult, RoadContext, SafetyState
from netra.simulation.node import NodeHealth

STATE_COLORS: dict[SafetyState, str] = {
    SafetyState.NORMAL_MONITORING: "#4A6FA5",  # Muted slate-blue (never green "all clear")
    SafetyState.SLOW_NOW: "#D99B26",           # Amber
    SafetyState.CONFLICT_RISK: "#E06D1F",      # Orange
    SafetyState.HIGH_RISK: "#D63838",          # Red
    SafetyState.DATA_UNCERTAIN: "#6C7A89",     # Neutral grey-blue
    SafetyState.SYSTEM_FAULT: "#8E44AD",       # Purple
}

STATE_DESCRIPTIONS: dict[SafetyState, str] = {
    SafetyState.NORMAL_MONITORING: "Monitoring active; no trigger observed from available data (not a safety guarantee).",
    SafetyState.SLOW_NOW: "Approach speed exceeds model-based advisory speed or stopping margin is low.",
    SafetyState.CONFLICT_RISK: "Predicted arrival intervals overlap at configured conflict point.",
    SafetyState.HIGH_RISK: "Multiple risk indicators or insufficient stopping margin under constrained conditions.",
    SafetyState.DATA_UNCERTAIN: "Calibration, tracking, speed, or node communication is insufficient for a dependable estimate.",
    SafetyState.SYSTEM_FAULT: "Video, configuration, or simulation processing fault.",
}


def render_advisory_banner(risk: RiskResult) -> None:
    """Render high-contrast advisory state banner with fail-safe wording."""
    color = STATE_COLORS.get(risk.state, "#6C7A89")
    desc = STATE_DESCRIPTIONS.get(risk.state, "")
    st.markdown(
        f"""
        <div style="border-left: 6px solid {color}; background-color: rgba(255,255,255,0.04);
                    padding: 14px 18px; border-radius: 6px; margin-bottom: 12px;">
            <div style="font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.06em; color: #A0AAB4;">
                Current Advisory State
            </div>
            <div style="font-size: 1.65rem; font-weight: 700; color: {color}; margin: 2px 0;">
                {risk.state.value}
            </div>
            <div style="font-size: 0.92rem; color: #D0D7DE;">
                {desc}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_provenance_banner(
    provenance_label: str,
    calibration_note: str,
    scope_note: str,
) -> None:
    """Display explicit data provenance, calibration status, and risk-scope notice."""
    st.markdown(
        f"""
        <div style="border: 1px solid #30363D; background-color: rgba(88, 166, 255, 0.06);
                    padding: 10px 14px; border-radius: 6px; margin-bottom: 10px;">
            <span style="font-weight: 700; color: #58A6FF;">DATA PROVENANCE: {provenance_label}</span>
            &nbsp;|&nbsp;
            <span style="color: #D0D7DE;">{scope_note}</span><br/>
            <span style="font-size: 0.85rem; color: #A0AAB4;">Calibration: {calibration_note}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_cards(risk: RiskResult, speed_source: str = "Estimated") -> None:
    """Render the key metric cards with explicit provenance and unavailable handling."""
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        f"Vehicle Speed ({speed_source})",
        f"{risk.estimated_speed_kmh:.1f} km/h" if risk.estimated_speed_kmh is not None else "Unavailable",
        help="Calibrated camera estimate or synthetic scenario input. Never computed from uncalibrated pixels.",
    )
    c2.metric(
        "Model Advisory Speed (Advisory)",
        f"{risk.advisory_speed_kmh:.1f} km/h" if risk.advisory_speed_kmh is not None else "Unavailable",
        help="Model-based advisory speed from SSD inversion. NOT a legal speed limit or guaranteed safe speed.",
    )
    c3.metric(
        "Stopping Distance (Model)",
        f"{risk.stopping_distance_m:.1f} m" if risk.stopping_distance_m is not None else "Unavailable",
        help="Estimated reaction + braking distance under configured friction and reaction time.",
    )
    c4.metric(
        "Sight Distance (Configured)",
        f"{risk.available_sight_distance_m:.1f} m",
        help="Configured available sight distance input for this road scenario.",
    )

    c5, c6, c7, c8 = st.columns(4)
    c5.metric(
        "Stopping Margin (Model)",
        f"{risk.stopping_margin_m:+.1f} m" if risk.stopping_margin_m is not None else "Unavailable",
        help="Configured sight distance minus estimated stopping distance.",
    )
    if risk.vehicle_a_eta_interval_s is not None and risk.vehicle_b_eta_interval_s is not None:
        a0, a1 = risk.vehicle_a_eta_interval_s
        b0, b1 = risk.vehicle_b_eta_interval_s
        eta_txt = f"A[{a0:.1f}-{a1:.1f}s] B[{b0:.1f}-{b1:.1f}s]"
    elif risk.arrival_time_s is not None:
        eta_txt = f"{risk.arrival_time_s:.1f} s"
    else:
        eta_txt = "N/A"
    c6.metric(
        "Conflict ETA Windows (Model)",
        eta_txt,
        help="Conservative arrival intervals for Vehicle A and Vehicle B toward conflict point (when both are available).",
    )
    c7.metric(
        "Conflict Status (Model)",
        risk.conflict_probability_or_category or "N/A",
        help="1D temporal arrival-window overlap category (not a crash probability).",
    )
    c8.metric(
        "Confidence",
        f"{risk.confidence * 100:.0f}%",
        help="Composite confidence reflecting calibration, tracking, motion quality, and node health.",
    )


def render_why_this_alert(risk: RiskResult) -> None:
    """Render the plain-language explanation and quality flags for the current result."""
    with st.expander("Why this alert? (Explanation & Inputs Snapshot)", expanded=True):
        st.markdown("**Observed Reasons:**")
        for r in risk.reasons:
            st.markdown(f"- {r}")
        if risk.data_quality_flags:
            st.markdown("**Data Quality Flags:** `" + "`, `".join(risk.data_quality_flags) + "`")
        with st.expander("Raw Inputs Snapshot (JSON)", expanded=False):
            st.json(risk.inputs_snapshot)


def build_road_schematic_figure(
    road_context: RoadContext,
    vehicle_positions_m: dict[str, float],
    stopping_distance_m: float | None,
) -> go.Figure:
    """Build a 1D road-axis schematic showing hazard zone, conflict point, and vehicles."""
    fig = go.Figure()

    # Road corridor [0, 200]
    fig.add_shape(
        type="rect",
        x0=0,
        x1=200,
        y0=-0.6,
        y1=0.6,
        fillcolor="#2D333B",
        line=dict(color="#545D68", width=1),
    )

    # Hazard zone
    fig.add_shape(
        type="rect",
        x0=road_context.hazard_zone_start_m,
        x1=road_context.hazard_zone_end_m,
        y0=-0.6,
        y1=0.6,
        fillcolor="rgba(224, 109, 31, 0.28)",
        line=dict(color="#E06D1F", width=1.5, dash="dot"),
    )

    if road_context.conflict_point_m is not None:
        fig.add_vline(
            x=road_context.conflict_point_m,
            line_dash="dash",
            line_color="#D63838",
            annotation_text=f"Conflict Point ({road_context.conflict_point_m:.0f}m)",
        )

    # Vehicles
    for idx, (vid, pos_m) in enumerate(vehicle_positions_m.items()):
        y_val = 0.2 if idx == 0 else -0.2
        color = "#58A6FF" if idx == 0 else "#F0883E"
        fig.add_trace(
            go.Scatter(
                x=[pos_m],
                y=[y_val],
                mode="markers+text",
                marker=dict(size=16, color=color, symbol="diamond"),
                text=[f"{vid} ({pos_m:.1f}m)"],
                textposition="top center" if idx == 0 else "bottom center",
                name=vid,
            )
        )
        if idx == 0 and stopping_distance_m is not None:
            fig.add_trace(
                go.Scatter(
                    x=[pos_m, pos_m + stopping_distance_m],
                    y=[y_val, y_val],
                    mode="lines",
                    line=dict(color="#D63838", width=3, dash="solid"),
                    name=f"SSD ({stopping_distance_m:.1f}m)",
                )
            )

    fig.update_layout(
        height=260,
        margin=dict(l=20, r=20, t=35, b=25),
        xaxis=dict(title="Road Axis Position (m)", range=[-5, 205]),
        yaxis=dict(visible=False, range=[-1.0, 1.0]),
        plot_bgcolor="#161B22",
        paper_bgcolor="#0D1117",
        font=dict(color="#E6EDF3"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0.0),
    )
    return fig


def build_ssd_comparison_figure(risk: RiskResult) -> go.Figure:
    """Bar chart comparing stopping distance vs available sight distance."""
    ssd = risk.stopping_distance_m or 0.0
    sight = risk.available_sight_distance_m
    fig = go.Figure(
        data=[
            go.Bar(
                x=["Estimated Stopping Distance", "Available Sight Distance"],
                y=[ssd, sight],
                marker_color=[
                    "#D63838" if ssd > sight else "#D99B26",
                    "#4A6FA5",
                ],
                text=[f"{ssd:.1f} m" if risk.stopping_distance_m is not None else "N/A", f"{sight:.1f} m"],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        height=280,
        margin=dict(l=20, r=20, t=30, b=20),
        yaxis_title="Distance (m)",
        plot_bgcolor="#161B22",
        paper_bgcolor="#0D1117",
        font=dict(color="#E6EDF3"),
    )
    return fig


def render_node_card(node_label: str, health: NodeHealth, age_s: float | None) -> None:
    """Render status card for simulated Node A or Node B."""
    color = (
        "#4A6FA5"
        if health == NodeHealth.ONLINE
        else ("#D99B26" if health == NodeHealth.STALE else "#D63838")
    )
    age_txt = f"{age_s:.2f} s" if age_s is not None else "N/A"
    st.markdown(
        f"""
        <div style="border: 1px solid {color}; border-radius: 6px; padding: 12px;">
            <div style="font-weight: 700; font-size: 1.05rem;">{node_label}</div>
            <div style="color: {color}; font-weight: 600; margin: 4px 0;">{health.value}</div>
            <div style="font-size: 0.85rem; color: #A0AAB4;">Last Message Age: {age_txt}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
