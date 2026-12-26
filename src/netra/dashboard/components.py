"""Reusable Streamlit dashboard components and visual design system for NETRA-SafeSpeed."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from netra.safety.models import RiskResult, RoadContext, SafetyState
from netra.simulation.node import NodeHealth

# Accessible, safety-oriented color palette (no green "guaranteed safe" state)
STATE_COLORS: dict[SafetyState, str] = {
    SafetyState.NORMAL_MONITORING: "#38BDF8",  # Calm cyan-blue (monitoring active, not safe)
    SafetyState.SLOW_NOW: "#F59E0B",           # Amber caution
    SafetyState.CONFLICT_RISK: "#F97316",      # Orange conflict
    SafetyState.HIGH_RISK: "#EF4444",          # High-contrast red
    SafetyState.DATA_UNCERTAIN: "#94A3B8",     # Neutral slate gray
    SafetyState.SYSTEM_FAULT: "#A855F7",       # Distinct purple fault
}

STATE_BADGES: dict[SafetyState, str] = {
    SafetyState.NORMAL_MONITORING: "MONITOR",
    SafetyState.SLOW_NOW: "CAUTION",
    SafetyState.CONFLICT_RISK: "CONFLICT",
    SafetyState.HIGH_RISK: "HIGH RISK",
    SafetyState.DATA_UNCERTAIN: "UNCERTAIN",
    SafetyState.SYSTEM_FAULT: "FAULT",
}

STATE_DESCRIPTIONS: dict[SafetyState, str] = {
    SafetyState.NORMAL_MONITORING: "System is monitoring the available inputs. This does not guarantee the road is safe.",
    SafetyState.SLOW_NOW: "The model indicates that reducing speed is advisable.",
    SafetyState.CONFLICT_RISK: "A modeled temporal conflict may exist at the configured conflict point.",
    SafetyState.HIGH_RISK: "The model indicates a serious risk condition requiring immediate attention.",
    SafetyState.DATA_UNCERTAIN: "Available data is insufficient, stale, or unreliable for a confident assessment.",
    SafetyState.SYSTEM_FAULT: "A system, camera, or perception failure has occurred.",
}


def inject_design_system_css() -> None:
    """Apply cohesive navy/charcoal technical styling for readability on laptop & demo screens."""
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #0B111A;
            color: #E2E8F0;
        }
        .netra-card {
            background-color: #131C2B;
            border: 1px solid #243247;
            border-radius: 8px;
            padding: 16px 18px;
            margin-bottom: 12px;
        }
        .netra-card-title {
            font-size: 0.82rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
            color: #2DD4BF;
            margin-bottom: 6px;
        }
        .netra-status-pill {
            display: inline-block;
            padding: 4px 10px;
            border-radius: 4px;
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.05em;
            background-color: rgba(45, 212, 191, 0.12);
            color: #2DD4BF;
            border: 1px solid rgba(45, 212, 191, 0.35);
        }
        .netra-section-label {
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.07em;
            text-transform: uppercase;
            color: #94A3B8;
            margin-top: 8px;
            margin-bottom: 4px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_advisory_banner(risk: RiskResult) -> None:
    """Render high-contrast advisory state banner with accessible badge and plain-language meaning."""
    color = STATE_COLORS.get(risk.state, "#94A3B8")
    badge = STATE_BADGES.get(risk.state, "STATUS")
    desc = STATE_DESCRIPTIONS.get(risk.state, "")
    st.markdown(
        f"""
        <div style="border-left: 6px solid {color}; background-color: #131C2B;
                    border-top: 1px solid #243247; border-right: 1px solid #243247;
                    border-bottom: 1px solid #243247;
                    padding: 14px 18px; border-radius: 8px; margin-bottom: 12px;">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <span style="font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.08em; color: #94A3B8;">
                    Current Advisory State
                </span>
                <span style="font-size: 0.75rem; font-weight: 700; padding: 2px 8px; border-radius: 4px;
                             background-color: rgba(255,255,255,0.06); color: {color}; border: 1px solid {color};">
                    {badge}
                </span>
            </div>
            <div style="font-size: 1.55rem; font-weight: 700; color: {color}; margin: 4px 0;">
                {risk.state.value}
            </div>
            <div style="font-size: 0.94rem; color: #E2E8F0; line-height: 1.4;">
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
        <div style="border: 1px solid #243247; background-color: rgba(45, 212, 191, 0.06);
                    padding: 10px 14px; border-radius: 6px; margin-bottom: 12px;">
            <span style="font-weight: 700; color: #2DD4BF;">DATA PROVENANCE: {provenance_label}</span>
            &nbsp;|&nbsp;
            <span style="color: #E2E8F0;">{scope_note}</span><br/>
            <span style="font-size: 0.85rem; color: #94A3B8;">Calibration: {calibration_note}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _metric_tile(label: str, value: str, sub: str = "", accent: str = "#E2E8F0") -> str:
    sub_html = f'<div style="font-size: 0.75rem; color: #94A3B8; margin-top: 2px;">{sub}</div>' if sub else ""
    return (
        f'<div class="netra-card" style="padding: 10px 12px; margin-bottom: 8px; min-height: 78px;">'
        f'<div style="font-size: 0.74rem; color: #94A3B8; text-transform: uppercase; letter-spacing: 0.04em;">{label}</div>'
        f'<div style="font-size: 1.18rem; font-weight: 700; color: {accent}; margin-top: 3px; line-height: 1.25;">{value}</div>'
        f"{sub_html}</div>"
    )


def render_metric_cards(risk: RiskResult, speed_source: str = "Estimated") -> None:
    """Render the key metric cards clearly grouped into Inputs vs Model Outputs without truncation."""
    st.markdown(
        '<div class="netra-section-label">Inputs (Measured / Estimated / Scenario-Assumed)</div>',
        unsafe_allow_html=True,
    )
    i1, i2, i3, i4 = st.columns(4)
    spd_txt = f"{risk.estimated_speed_kmh:.1f} km/h" if risk.estimated_speed_kmh is not None else "Unavailable"
    i1.markdown(_metric_tile(f"Vehicle Speed ({speed_source})", spd_txt, accent="#38BDF8"), unsafe_allow_html=True)
    i2.markdown(_metric_tile("Sight Distance (Configured)", f"{risk.available_sight_distance_m:.1f} m"), unsafe_allow_html=True)
    i3.markdown(_metric_tile("Input Confidence", f"{risk.confidence * 100:.0f}%"), unsafe_allow_html=True)
    i4.markdown(_metric_tile("Track / Source ID", risk.track_id or "None"), unsafe_allow_html=True)

    st.markdown(
        '<div class="netra-section-label">Model-Calculated Outputs (Decision-Support Only)</div>',
        unsafe_allow_html=True,
    )
    o1, o2, o3, o4 = st.columns(4)
    adv_txt = f"{risk.advisory_speed_kmh:.1f} km/h" if risk.advisory_speed_kmh is not None else "Unavailable"
    ssd_txt = f"{risk.stopping_distance_m:.1f} m" if risk.stopping_distance_m is not None else "Unavailable"
    mrg_txt = f"{risk.stopping_margin_m:+.1f} m" if risk.stopping_margin_m is not None else "Unavailable"
    if risk.vehicle_a_eta_interval_s is not None and risk.vehicle_b_eta_interval_s is not None:
        a0, a1 = risk.vehicle_a_eta_interval_s
        b0, b1 = risk.vehicle_b_eta_interval_s
        eta_txt = f"A: {a0:.1f}–{a1:.1f}s | B: {b0:.1f}–{b1:.1f}s"
    elif risk.arrival_time_s is not None:
        eta_txt = f"{risk.arrival_time_s:.1f} s"
    else:
        eta_txt = "N/A"
    o1.markdown(_metric_tile("Model Advisory Speed", adv_txt, "Not a legal limit", accent="#2DD4BF"), unsafe_allow_html=True)
    o2.markdown(_metric_tile("Stopping Distance (Model)", ssd_txt), unsafe_allow_html=True)
    o3.markdown(
        _metric_tile(
            "Stopping Margin (Model)",
            mrg_txt,
            accent="#EF4444" if (risk.stopping_margin_m is not None and risk.stopping_margin_m < 0) else "#E2E8F0",
        ),
        unsafe_allow_html=True,
    )
    o4.markdown(
        _metric_tile("Conflict ETA Windows", eta_txt, risk.conflict_probability_or_category or "N/A", accent="#F59E0B"),
        unsafe_allow_html=True,
    )


def render_why_this_alert(risk: RiskResult) -> None:
    """Render the plain-language explanation and quality flags for the current result."""
    with st.expander("Why this alert? (Plain-Language Explanation & Inputs Snapshot)", expanded=True):
        st.markdown("**Observed Reasons:**")
        for r in risk.reasons:
            st.markdown(f"- {r}")
        if risk.data_quality_flags:
            st.markdown("**Data Quality Flags:** `" + "`, `".join(risk.data_quality_flags) + "`")
        with st.expander("Raw Inputs Snapshot (JSON)", expanded=False):
            st.json(risk.inputs_snapshot)


def render_risk_state_legend() -> None:
    """Render an accessible 6-state visual legend explaining every safety state."""
    states = [
        SafetyState.NORMAL_MONITORING,
        SafetyState.SLOW_NOW,
        SafetyState.CONFLICT_RISK,
        SafetyState.HIGH_RISK,
        SafetyState.DATA_UNCERTAIN,
        SafetyState.SYSTEM_FAULT,
    ]
    cols = st.columns(3)
    for idx, state in enumerate(states):
        col = cols[idx % 3]
        color = STATE_COLORS[state]
        badge = STATE_BADGES[state]
        desc = STATE_DESCRIPTIONS[state]
        with col:
            st.markdown(
                f"""
                <div style="border-left: 4px solid {color}; background-color: #131C2B;
                            border-top: 1px solid #243247; border-right: 1px solid #243247;
                            border-bottom: 1px solid #243247; padding: 12px 14px;
                            border-radius: 6px; margin-bottom: 10px; min-height: 118px;">
                    <div style="display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 6px;">
                        <span style="font-weight: 700; color: {color}; font-size: 0.90rem;">{state.value}</span>
                        <span style="font-size: 0.68rem; font-weight: 700; color: {color}; white-space: nowrap;
                                     border: 1px solid {color}; padding: 1px 6px; border-radius: 3px;">{badge}</span>
                    </div>
                    <div style="font-size: 0.85rem; color: #CBD5E1; margin-top: 6px; line-height: 1.38;">
                        {desc}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def build_road_schematic_figure(
    road_context: RoadContext,
    vehicle_positions_m: dict[str, float],
    stopping_distance_m: float | None,
) -> go.Figure:
    """Build a 1D road-axis schematic showing hazard zone, conflict point, and vehicles."""
    fig = go.Figure()

    fig.add_shape(
        type="rect",
        x0=0,
        x1=200,
        y0=-0.6,
        y1=0.6,
        fillcolor="#1E293B",
        line=dict(color="#475569", width=1),
    )

    fig.add_shape(
        type="rect",
        x0=road_context.hazard_zone_start_m,
        x1=road_context.hazard_zone_end_m,
        y0=-0.6,
        y1=0.6,
        fillcolor="rgba(249, 115, 22, 0.25)",
        line=dict(color="#F97316", width=1.5, dash="dot"),
    )

    if road_context.conflict_point_m is not None:
        fig.add_vline(
            x=road_context.conflict_point_m,
            line_dash="dash",
            line_color="#EF4444",
            annotation_text=f"Conflict Point ({road_context.conflict_point_m:.0f} m)",
        )

    for idx, (vid, pos_m) in enumerate(vehicle_positions_m.items()):
        y_val = 0.2 if idx == 0 else -0.2
        color = "#38BDF8" if idx == 0 else "#F59E0B"
        fig.add_trace(
            go.Scatter(
                x=[pos_m],
                y=[y_val],
                mode="markers+text",
                marker=dict(size=15, color=color, symbol="diamond"),
                text=[f"{vid} ({pos_m:.1f} m)"],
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
                    line=dict(color="#EF4444", width=3, dash="solid"),
                    name=f"Stopping Distance ({stopping_distance_m:.1f} m)",
                )
            )

    fig.update_layout(
        title=dict(text="Modeled Road Corridor & Stopping Distance", font=dict(size=14, color="#E2E8F0"), x=0.0),
        height=310,
        margin=dict(l=20, r=20, t=48, b=88),
        xaxis=dict(
            title=dict(text="Road Axis Position (metres)", font=dict(color="#CBD5E1")),
            tickfont=dict(color="#CBD5E1"),
            range=[-5, 205],
        ),
        yaxis=dict(visible=False, range=[-1.0, 1.0]),
        plot_bgcolor="#0F172A",
        paper_bgcolor="#0B111A",
        font=dict(color="#E2E8F0"),
        legend=dict(orientation="h", yanchor="top", y=-0.38, x=0.0, font=dict(color="#CBD5E1")),
    )
    return fig


def build_ssd_comparison_figure(risk: RiskResult) -> go.Figure:
    """Bar chart comparing stopping distance vs available sight distance."""
    ssd = risk.stopping_distance_m or 0.0
    sight = risk.available_sight_distance_m
    fig = go.Figure(
        data=[
            go.Bar(
                x=["Stopping Distance", "Sight Distance"],
                y=[ssd, sight],
                marker_color=[
                    "#EF4444" if ssd > sight else "#F59E0B",
                    "#38BDF8",
                ],
                text=[
                    f"{ssd:.1f} m" if risk.stopping_distance_m is not None else "Unavailable",
                    f"{sight:.1f} m",
                ],
                textposition="auto",
            )
        ]
    )
    fig.update_layout(
        title=dict(text="Stopping Distance vs. Sight Distance (m)", font=dict(size=14, color="#E2E8F0"), x=0.0),
        height=285,
        margin=dict(l=20, r=20, t=48, b=25),
        xaxis=dict(tickfont=dict(color="#CBD5E1")),
        yaxis=dict(title=dict(text="Distance (m)", font=dict(color="#CBD5E1")), tickfont=dict(color="#CBD5E1")),
        plot_bgcolor="#0F172A",
        paper_bgcolor="#0B111A",
        font=dict(color="#E2E8F0"),
    )
    return fig


def render_node_card(node_label: str, health: NodeHealth, age_s: float | None) -> None:
    """Render status card for simulated Node A or Node B."""
    color = (
        "#38BDF8"
        if health == NodeHealth.ONLINE
        else ("#F59E0B" if health == NodeHealth.STALE else "#EF4444")
    )
    age_txt = f"{age_s:.2f} s" if age_s is not None else "N/A"
    st.markdown(
        f"""
        <div style="border: 1px solid {color}; background-color: #131C2B; border-radius: 8px; padding: 12px 14px;">
            <div style="font-weight: 700; font-size: 1.0rem; color: #E2E8F0;">{node_label}</div>
            <div style="color: {color}; font-weight: 700; margin: 4px 0;">{health.value}</div>
            <div style="font-size: 0.85rem; color: #94A3B8;">Last Message Age: {age_txt}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
