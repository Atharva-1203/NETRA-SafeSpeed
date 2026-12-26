"""NETRA-SafeSpeed Streamlit Dashboard Entry Point."""

from __future__ import annotations

from pathlib import Path
import sys
import time

_SRC_DIR = Path(__file__).resolve().parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

import pandas as pd
import streamlit as st

from netra import __version__
from netra.calibration.scene_calibration import default_synthetic_calibration
from netra.config.loader import discover_scenarios, load_scenario_config
from netra.dashboard.components import (
    build_road_schematic_figure,
    build_ssd_comparison_figure,
    inject_design_system_css,
    render_advisory_banner,
    render_metric_cards,
    render_node_card,
    render_provenance_banner,
    render_risk_state_legend,
    render_why_this_alert,
)
from netra.safety.models import RoadContext
from netra.safety.stopping_distance import effective_deceleration_mps2
from netra.simulation.scenarios import run_synthetic_scenario
from netra.storage.event_store import EventStore
from netra.storage.export import export_events_csv, export_events_json
from netra.utils.logging_config import setup_logging
from netra.video.pipeline import VideoPipelineOutput, run_video_pipeline
from netra.video.source import (
    FileVideoSource,
    SyntheticRoadVideoSource,
    WebcamVideoSource,
)

logger = setup_logging(log_file=Path("logs/netra.log"))

NAV_PAGES = [
    "Overview",
    "Road Scenarios",
    "Video Perception",
    "Architecture & Legend",
    "Scenario Config",
    "Results & Events",
]

SCENARIO_META: dict[str, dict[str, str | int]] = {
    "demo_restricted_sight": {
        "label": "Scenario A — Restricted Sight Distance",
        "key_step": 5,
        "happening": "A single vehicle approaches a 45 m blind curve at 64.8 km/h (18 m/s).",
        "evaluated": "Whether estimated stopping distance fits within available sight distance.",
        "assumed": "Sight distance 45 m, reaction time 1.5 s, friction 0.45, safety margin 5 m.",
        "calculated": "Model advisory speed (47.9 km/h) and stopping distance (63.7 m).",
        "observe": "At Step 5 (t=2.5s), stopping distance exceeds sight distance -> HIGH_RISK. After t>=7.5s, the vehicle exits the hazard zone and clears to NORMAL_MONITORING.",
    },
    "demo_oncoming_conflict": {
        "label": "Scenario B — Two-Vehicle Conflict (Narrow Road)",
        "key_step": 10,
        "happening": "Two vehicles approach a 100 m blind-curve conflict point on a 4.5 m narrow road.",
        "evaluated": "Narrow-road half-sight-distance + temporal ETA-interval overlap from Node A & Node B.",
        "assumed": "Road width 4.5 m (<5.5 m halves usable sight from 55 m to 27.5 m), friction 0.50.",
        "calculated": "Conservative ETA windows for both vehicles and shared-lane advisory speed (33.2 km/h).",
        "observe": "At Step 10 (t=5.0s), ETA intervals overlap at 100 m -> HIGH_RISK / HIGH_CONCERN with both ETA windows displayed.",
    },
    "demo_communication_fault": {
        "label": "Scenario C — Communication Fault / Stale Node",
        "key_step": 24,
        "happening": "Opposing vehicles approach under reduced dusk visibility; Node B disconnects at t=3.0 s.",
        "evaluated": "Whether the risk engine fails safely when cooperative Node B data becomes stale/offline.",
        "assumed": "Message TTL 2.0 s, heartbeat timeout 3.0 s, packet loss 5%, Node B disconnect at 3.0 s.",
        "calculated": "Node B message age, heartbeat timeout, and fail-safe state downgrade.",
        "observe": "At Step 2 (t=1.0s), system is HIGH_RISK with Node B ONLINE. After disconnect (Step 24, t=12.0s), Node B is OFFLINE and state becomes DATA_UNCERTAIN (never an all-clear).",
    },
}


def _init_session_state() -> None:
    defaults = {
        "nav_page": "Overview",
        "selected_scenario_id": "demo_restricted_sight",
        "step_idx": 0,
        "event_store": EventStore(),
        "video_speed_mps": 16.0,
        "video_src_kind": "Synthetic Road Scene (Calibrated Demo)",
        "video_use_cal": True,
        "video_pipe_out": None,
        "video_last_error": None,
        "video_frame_idx": 0,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _run_video_demo_clip(
    source_kind: str,
    file_path: str,
    webcam_idx: int,
    use_calibration: bool,
    road_context: RoadContext,
    show_overlays: bool,
) -> VideoPipelineOutput:
    """Run the single-vehicle video perception pipeline with strict calibration isolation."""
    if source_kind == "Synthetic Road Scene (Calibrated Demo)":
        src = SyntheticRoadVideoSource(
            fps=15.0, duration_s=5.0, speed_mps=st.session_state.video_speed_mps
        )
        source_tag = "synthetic_road_scene"
        provenance = "SYNTHETIC CALIBRATED VIDEO" if use_calibration else "UNCALIBRATED VIDEO"
        calibration = default_synthetic_calibration() if use_calibration else None
    elif source_kind == "Bundled Demo Clip (demo_rural_approach.mp4)":
        src = FileVideoSource(Path("assets/demo_video/demo_rural_approach.mp4"))
        source_tag = "bundled_demo_clip"
        provenance = "LOCAL VIDEO (UNCALIBRATED)"
        calibration = default_synthetic_calibration() if use_calibration else None
    elif source_kind == "Local Video File":
        src = FileVideoSource(file_path)
        source_tag = "local_video"
        provenance = "LOCAL VIDEO (UNCALIBRATED)"
        calibration = default_synthetic_calibration() if use_calibration else None
    else:
        src = WebcamVideoSource(webcam_idx)
        source_tag = "webcam"
        provenance = "WEBCAM (FINITE CAPTURE / UNCALIBRATED)"
        calibration = default_synthetic_calibration() if use_calibration else None

    return run_video_pipeline(
        video_source=src,
        source_tag=source_tag,
        provenance_label=provenance,
        road_context=road_context,
        calibration=calibration,
        show_overlays=show_overlays,
        max_frames=45 if src.is_live() else 75,
    )


def _activate_video_demo(road_ctx: RoadContext, use_cal: bool) -> None:
    """Run calibrated or uncalibrated synthetic video demo and navigate to Video Perception."""
    st.session_state.nav_page = "Video Perception"
    st.session_state.video_src_kind = "Synthetic Road Scene (Calibrated Demo)"
    st.session_state.video_use_cal = use_cal
    t0 = time.perf_counter()
    pipe_out = _run_video_demo_clip(
        "Synthetic Road Scene (Calibrated Demo)",
        "assets/demo_video/demo_rural_approach.mp4",
        0,
        use_cal,
        road_ctx,
        True,
    )
    elapsed = time.perf_counter() - t0
    if pipe_out.error or not pipe_out.frames:
        st.session_state.video_pipe_out = None
        st.session_state.video_last_error = pipe_out.error or "No frames processed."
    else:
        st.session_state.video_last_error = None
        st.session_state.video_pipe_out = pipe_out
        st.session_state.video_frame_idx = len(pipe_out.frames) - 1
        st.session_state.video_proc_fps = len(pipe_out.frames) / max(0.01, elapsed)
        for f_res in pipe_out.frames[::5]:
            st.session_state.event_store.record(f_res.risk_result, f"video_{road_ctx.scenario_id}")


def main() -> None:
    st.set_page_config(
        page_title="NETRA-SafeSpeed",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_design_system_css()
    _init_session_state()

    scenarios = discover_scenarios("config")
    if not scenarios:
        st.error("No demo scenario YAML files found in `config/`.")
        return

    scenario_ids = list(scenarios.keys())
    if st.session_state.selected_scenario_id not in scenario_ids:
        st.session_state.selected_scenario_id = scenario_ids[0]

    # Sidebar: Guided Judge Demo + Scenario & Channel Controls
    with st.sidebar:
        st.markdown("### Guided Judge Demo")
        st.caption("One-click presets using the live risk engine:")

        if st.button("1. Restricted Sight (Scenario A)", use_container_width=True):
            st.session_state.selected_scenario_id = "demo_restricted_sight"
            st.session_state.step_idx = int(SCENARIO_META["demo_restricted_sight"]["key_step"])
            st.session_state.nav_page = "Road Scenarios"
            st.rerun()

        if st.button("2. Two-Vehicle Conflict (Scenario B)", use_container_width=True):
            st.session_state.selected_scenario_id = "demo_oncoming_conflict"
            st.session_state.step_idx = int(SCENARIO_META["demo_oncoming_conflict"]["key_step"])
            st.session_state.nav_page = "Road Scenarios"
            st.rerun()

        if st.button("3. Comm Fault / Uncertain (Scenario C)", use_container_width=True):
            st.session_state.selected_scenario_id = "demo_communication_fault"
            st.session_state.step_idx = int(SCENARIO_META["demo_communication_fault"]["key_step"])
            st.session_state.nav_page = "Road Scenarios"
            st.rerun()

        if st.button("4. Calibrated Video Perception", use_container_width=True):
            cfg_tmp = load_scenario_config(scenarios[st.session_state.selected_scenario_id])
            _activate_video_demo(cfg_tmp.road_context, use_cal=True)
            st.rerun()

        if st.button("5. Uncalibrated Guard (No km/h)", use_container_width=True):
            cfg_tmp = load_scenario_config(scenarios[st.session_state.selected_scenario_id])
            _activate_video_demo(cfg_tmp.road_context, use_cal=False)
            st.rerun()

        st.divider()
        st.markdown("### Scenario & Channel Controls")
        selected_id = st.selectbox(
            "Active Road Scenario",
            scenario_ids,
            index=scenario_ids.index(st.session_state.selected_scenario_id),
            format_func=lambda sid: str(SCENARIO_META.get(sid, {}).get("label", sid)),
        )
        if selected_id != st.session_state.selected_scenario_id:
            st.session_state.selected_scenario_id = selected_id
            st.session_state.step_idx = 0
            st.rerun()

        base_cfg = load_scenario_config(scenarios[selected_id])
        force_fault = st.checkbox(
            "Simulate Node B Disconnect (t = 3.0 s)",
            value=(base_cfg.node_simulation.node_b_disconnect_at_s is not None),
        )
        packet_loss = st.slider(
            "Simulated Packet Loss",
            min_value=0.0,
            max_value=0.5,
            value=float(base_cfg.node_simulation.packet_loss_prob),
            step=0.05,
        )

        if st.button("Reset Session & Event Log", use_container_width=True):
            st.session_state.step_idx = 0
            st.session_state.event_store.clear()
            st.session_state.video_pipe_out = None
            st.session_state.video_last_error = None
            st.rerun()

    # Editable RoadContext overrides (persisted per scenario)
    ctx_key = f"road_ctx_{selected_id}"
    if ctx_key not in st.session_state:
        st.session_state[ctx_key] = base_cfg.road_context.model_copy()
    road_ctx: RoadContext = st.session_state[ctx_key]

    edited_cfg = base_cfg.model_copy(update={"road_context": road_ctx})
    disconnect_at = 3.0 if force_fault else None

    steps, comm_events, _ = run_synthetic_scenario(
        edited_cfg,
        force_node_b_disconnect_at_s=disconnect_at,
        packet_loss_override=packet_loss,
    )

    if st.session_state.step_idx >= len(steps):
        st.session_state.step_idx = len(steps) - 1
    current_step = steps[st.session_state.step_idx]
    current_risk = current_step.risk_result

    pipe_out: VideoPipelineOutput | None = st.session_state.get("video_pipe_out")
    video_err: str | None = st.session_state.get("video_last_error")
    active_video_risk = None
    if pipe_out and pipe_out.frames:
        v_idx = min(
            st.session_state.get("video_frame_idx", len(pipe_out.frames) - 1),
            len(pipe_out.frames) - 1,
        )
        active_video_risk = pipe_out.frames[v_idx].risk_result

    active_page = st.session_state.nav_page
    is_video_page = active_page == "Video Perception"

    # Top Header (strictly reflects active context, never truncated)
    h1, h2 = st.columns([2.8, 2.2])
    with h1:
        st.markdown("## NETRA-SafeSpeed")
        st.caption(
            "Networked Early Threat Recognition & Road-risk Advisory  |  "
            "SOFTWARE PROOF OF CONCEPT — NOT FOR REAL-ROAD DEPLOYMENT"
        )
    with h2:
        view_lbl = "VIDEO" if is_video_page else "SIMULATION"
        if is_video_page:
            health_lbl = (
                "SYSTEM_FAULT"
                if video_err
                else (active_video_risk.state.value if active_video_risk is not None else "DATA_UNCERTAIN")
            )
            time_lbl = f"{active_video_risk.timestamp_s:.1f} s" if active_video_risk is not None else "Not Run"
        else:
            health_lbl = current_risk.state.value
            time_lbl = f"{current_step.sim_time_s:.1f} / {edited_cfg.duration_s:.0f} s"
        st.markdown(
            f"""
            <div style="display: flex; gap: 12px; justify-content: flex-end; flex-wrap: wrap; margin-top: 6px;">
                <div class="netra-card" style="padding: 8px 12px; margin: 0; min-width: 110px;">
                    <div style="font-size: 0.72rem; color: #94A3B8; text-transform: uppercase;">Active View</div>
                    <div style="font-size: 1.05rem; font-weight: 700; color: #2DD4BF;">{view_lbl}</div>
                </div>
                <div class="netra-card" style="padding: 8px 12px; margin: 0; min-width: 150px;">
                    <div style="font-size: 0.72rem; color: #94A3B8; text-transform: uppercase;">System Health</div>
                    <div style="font-size: 1.05rem; font-weight: 700; color: #E2E8F0;">{health_lbl}</div>
                </div>
                <div class="netra-card" style="padding: 8px 12px; margin: 0; min-width: 105px;">
                    <div style="font-size: 0.72rem; color: #94A3B8; text-transform: uppercase;">{'Video' if is_video_page else 'Sim'} Time</div>
                    <div style="font-size: 1.05rem; font-weight: 700; color: #E2E8F0;">{time_lbl}</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    # Programmatic Top Navigation Bar
    selected_nav = st.radio(
        "Navigation",
        NAV_PAGES,
        index=NAV_PAGES.index(active_page),
        horizontal=True,
        label_visibility="collapsed",
    )
    if selected_nav != active_page:
        st.session_state.nav_page = selected_nav
        st.rerun()

    st.divider()

    # =========================================================================
    # PAGE 1: OVERVIEW (JUDGE-FIRST HOME SCREEN)
    # =========================================================================
    if active_page == "Overview":
        st.markdown(
            '<span class="netra-status-pill">SOFTWARE PROOF OF CONCEPT  |  SYNTHETIC TESTED  |  FIELD VALIDATION PENDING</span>',
            unsafe_allow_html=True,
        )
        st.markdown("### Physics-Informed Road-Risk Advisory Prototype")
        st.write(
            "NETRA-SafeSpeed combines stopping-distance physics, calibration-aware video motion estimation, "
            "and temporal conflict prediction to surface potential road hazards earlier—with explicit uncertainty handling. "
            "It does **not** guarantee road safety or replace certified traffic-control systems."
        )

        st.markdown(
            """
            <div class="netra-card">
                <div class="netra-card-title">The Problem Addressed</div>
                On restricted-visibility rural roads (blind curves, narrow shared lanes, hidden junctions), drivers may
                encounter oncoming or stopped hazards too late to stop comfortably. Binary "vehicle detected" blinkers
                ignore approach speed, stopping distance, and sensor/communication failures.
            </div>
            """,
            unsafe_allow_html=True,
        )

        c1, c2, c3 = st.columns(3)
        with c1:
            st.markdown(
                """
                <div class="netra-card">
                    <div class="netra-card-title">1. PERCEIVE</div>
                    Estimate motion and direction from calibrated video (OpenCV MOG2 + tracker + source-isolated
                    homography), or mark uncalibrated/stale tracks uncertain.
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Analyze a Demo Video", type="primary", use_container_width=True):
                _activate_video_demo(road_ctx, use_cal=True)
                st.rerun()
        with c2:
            st.markdown(
                """
                <div class="netra-card">
                    <div class="netra-card-title">2. PREDICT</div>
                    Evaluate SI stopping distance, narrow-road half-sight-distance advisory speed, and 1D temporal
                    conflict-window overlap across opposing approaches.
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Explore Road Scenarios", type="primary", use_container_width=True):
                st.session_state.selected_scenario_id = "demo_restricted_sight"
                st.session_state.step_idx = int(SCENARIO_META["demo_restricted_sight"]["key_step"])
                st.session_state.nav_page = "Road Scenarios"
                st.rerun()
        with c3:
            st.markdown(
                """
                <div class="netra-card">
                    <div class="netra-card-title">3. ADVISE</div>
                    Present explainable, fail-safe risk states (no green "safe" light), JSON input snapshots,
                    and simulated two-node fault handling.
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("System Architecture", use_container_width=True):
                st.session_state.nav_page = "Architecture & Legend"
                st.rerun()

        st.markdown("#### Risk State Legend (At a Glance)")
        render_risk_state_legend()

    # =========================================================================
    # PAGE 2: ROAD SCENARIOS (SCENARIO SIMULATOR)
    # =========================================================================
    elif active_page == "Road Scenarios":
        meta = SCENARIO_META.get(edited_cfg.scenario_id, {})
        render_provenance_banner(
            provenance_label="SYNTHETIC SCENARIO (SOFTWARE SIMULATION)",
            calibration_note="Exact scenario coordinates (not camera-derived or real-road measured).",
            scope_note="Cooperative two-node conflict & stopping-distance simulation.",
        )

        with st.expander(f"Scenario Guide: {meta.get('label', edited_cfg.name)}", expanded=True):
            g1, g2 = st.columns(2)
            with g1:
                st.markdown(f"- **What is happening:** {meta.get('happening', edited_cfg.purpose)}")
                st.markdown(f"- **Risk evaluated:** {meta.get('evaluated', '-')}")
                st.markdown(f"- **Assumed inputs:** {meta.get('assumed', '-')}")
            with g2:
                st.markdown(f"- **What NETRA calculates:** {meta.get('calculated', '-')}")
                st.markdown(f"- **What to observe:** {meta.get('observe', '-')}")

        # Replay controls (buttons on clean full row, slider below so nothing truncates)
        c_key, c_prev, c_next, c_full = st.columns([1.4, 1.0, 1.0, 1.6])
        with c_key:
            key_step = int(meta.get("key_step", 0))
            if st.button("Key Moment", type="primary", use_container_width=True):
                st.session_state.step_idx = min(key_step, len(steps) - 1)
                st.session_state.event_store.record(
                    steps[st.session_state.step_idx].risk_result, edited_cfg.scenario_id
                )
                st.rerun()
        with c_prev:
            if st.button("Prev Step", use_container_width=True) and st.session_state.step_idx > 0:
                st.session_state.step_idx -= 1
                st.rerun()
        with c_next:
            if st.button("Next Step", use_container_width=True) and st.session_state.step_idx < len(steps) - 1:
                st.session_state.step_idx += 1
                st.session_state.event_store.record(
                    steps[st.session_state.step_idx].risk_result, edited_cfg.scenario_id
                )
                st.rerun()
        with c_full:
            if st.button("Full Replay & Log", use_container_width=True):
                st.session_state.event_store.clear()
                for s in steps:
                    st.session_state.event_store.record(s.risk_result, edited_cfg.scenario_id)
                st.session_state.step_idx = len(steps) - 1
                st.rerun()

        new_idx = st.slider(
            "Replay Step",
            min_value=0,
            max_value=len(steps) - 1,
            value=st.session_state.step_idx,
        )
        if new_idx != st.session_state.step_idx:
            st.session_state.step_idx = new_idx
            st.rerun()

        col_scene, col_state = st.columns([1.35, 1.0])
        with col_scene:
            fig = build_road_schematic_figure(
                road_ctx,
                current_step.vehicle_positions_m,
                current_risk.stopping_distance_m,
            )
            st.plotly_chart(fig, use_container_width=True)
            st.plotly_chart(build_ssd_comparison_figure(current_risk), use_container_width=True)
        with col_state:
            render_advisory_banner(current_risk)
            render_why_this_alert(current_risk)

        render_metric_cards(current_risk, speed_source="Scenario-Assumed")

        st.markdown("#### Simulated Roadside Nodes (Node A & Node B)")
        nc1, nc2 = st.columns(2)
        with nc1:
            render_node_card("Node A (Approach A — Simulated)", current_step.node_a_health, current_step.node_a_age_s)
        with nc2:
            render_node_card("Node B (Approach B — Simulated)", current_step.node_b_health, current_step.node_b_age_s)

        with st.expander("Simulated Vehicles & Channel Event Stream", expanded=False):
            veh_rows = [
                {
                    "Vehicle ID": v.vehicle_id,
                    "Node": v.node_id,
                    "Class": v.class_name,
                    "Position (m)": round(current_step.vehicle_positions_m.get(v.vehicle_id, v.initial_position_m), 1),
                    "Assumed Speed (km/h)": round(v.speed_mps * 3.6, 1),
                    "Direction": "Approach A (+1)" if v.direction > 0 else "Approach B (-1)",
                    "Provenance": "Synthetic Scenario Input",
                }
                for v in edited_cfg.vehicles
            ]
            st.dataframe(pd.DataFrame(veh_rows), use_container_width=True, hide_index=True)
            ev_rows = [
                {
                    "Time (s)": e.sim_time_s,
                    "Node": e.source_node_id,
                    "Seq": e.sequence_number,
                    "Status": e.status,
                    "Latency (ms)": round(e.latency_ms, 1) if e.latency_ms is not None else None,
                    "Detail": e.detail,
                }
                for e in comm_events[-25:]
            ]
            st.dataframe(pd.DataFrame(ev_rows), use_container_width=True, hide_index=True)

    # =========================================================================
    # PAGE 3: VIDEO PERCEPTION
    # =========================================================================
    elif active_page == "Video Perception":
        st.subheader("Single-Vehicle Video Perception Pipeline")
        st.info(
            "**Workflow:** 1. Select video source  →  2. Confirm calibration  →  3. Run motion estimation  →  "
            "4. Inspect detected motion & uncertainty  →  5. Review advisory state.  \n"
            "*Camera speed depends on valid calibration and tracking quality; uncalibrated or mismatched video never fabricates km/h.*"
        )

        src_options = [
            "Synthetic Road Scene (Calibrated Demo)",
            "Bundled Demo Clip (demo_rural_approach.mp4)",
            "Local Video File",
            "Webcam (Finite Capture / Replay)",
        ]
        vc1, vc2 = st.columns([1.6, 1.4])
        with vc1:
            src_kind = st.selectbox(
                "1. Video Source",
                src_options,
                index=src_options.index(st.session_state.video_src_kind)
                if st.session_state.video_src_kind in src_options
                else 0,
            )
            st.session_state.video_src_kind = src_kind
        with vc2:
            use_cal = st.checkbox(
                "2. Apply Synthetic 800x450 Calibration",
                value=bool(st.session_state.video_use_cal),
                help="Source-isolated: valid ONLY for Synthetic Road Scene. Rejected on local/bundled/webcam footage.",
            )
            st.session_state.video_use_cal = use_cal
            show_ov = st.checkbox("Show Detection Overlays", value=True)

        vc3, vc4 = st.columns([2.2, 0.8])
        with vc3:
            file_path = st.text_input("Local Video Path", value="assets/demo_video/demo_rural_approach.mp4")
        with vc4:
            cam_idx = int(st.number_input("Webcam Idx", min_value=0, max_value=5, value=0))

        if src_kind == "Synthetic Road Scene (Calibrated Demo)":
            st.session_state.video_speed_mps = st.slider(
                "Synthetic Vehicle Ground-Truth Speed (m/s)",
                4.0,
                22.0,
                float(st.session_state.video_speed_mps),
                1.0,
            )

        if st.button("3. Process Video Sequence", type="primary"):
            with st.spinner("Running Detector -> Tracker -> Calibration -> MotionEstimator -> StateMachine..."):
                t0 = time.perf_counter()
                pipe_out = _run_video_demo_clip(
                    src_kind, file_path, cam_idx, use_cal, road_ctx, show_ov
                )
                elapsed = time.perf_counter() - t0
            if pipe_out.error:
                st.session_state.video_pipe_out = None
                st.session_state.video_last_error = pipe_out.error
                st.error(
                    f"Video source error: {pipe_out.error}  \n"
                    "Next step: Select **Synthetic Road Scene (Calibrated Demo)** or switch to **Road Scenarios**."
                )
            elif not pipe_out.frames:
                st.session_state.video_pipe_out = None
                st.session_state.video_last_error = "No frames were read from the video source."
                st.warning("No frames were read. Check the file path or choose Synthetic Road Scene.")
            else:
                st.session_state.video_last_error = None
                st.session_state.video_pipe_out = pipe_out
                st.session_state.video_frame_idx = len(pipe_out.frames) - 1
                st.session_state.video_proc_fps = len(pipe_out.frames) / max(0.01, elapsed)
                for f_res in pipe_out.frames[::5]:
                    st.session_state.event_store.record(f_res.risk_result, f"video_{road_ctx.scenario_id}")
                st.rerun()

        pipe_out = st.session_state.get("video_pipe_out")
        if pipe_out and pipe_out.frames:
            render_provenance_banner(
                provenance_label=pipe_out.provenance_label,
                calibration_note=f"{pipe_out.calibration_status.value} — {pipe_out.calibration_note}",
                scope_note="Single-vehicle stopping-distance & advisory-speed demo (cooperative 2-node conflict is in Road Scenarios).",
            )
            f_idx = st.slider(
                "Inspect Frame",
                0,
                len(pipe_out.frames) - 1,
                min(st.session_state.get("video_frame_idx", len(pipe_out.frames) - 1), len(pipe_out.frames) - 1),
            )
            st.session_state.video_frame_idx = f_idx
            f_res = pipe_out.frames[f_idx]

            c_img, c_info = st.columns([1.35, 1.0])
            with c_img:
                st.image(
                    f_res.rgb_frame,
                    caption=(
                        f"Frame {f_idx} | Detector: {pipe_out.detector_name} | "
                        f"Processing FPS: {st.session_state.get('video_proc_fps', 0.0):.1f}"
                    ),
                    use_container_width=True,
                )
            with c_info:
                render_advisory_banner(f_res.risk_result)
                render_why_this_alert(f_res.risk_result)

            render_metric_cards(f_res.risk_result, speed_source="Camera-Estimated")
            if f_res.track_rows:
                st.markdown("#### Active Track Motion Estimates")
                st.dataframe(pd.DataFrame(f_res.track_rows), use_container_width=True, hide_index=True)
            else:
                st.info("No active vehicle tracks on this frame.")
        elif not video_err:
            st.info("Click **3. Process Video Sequence** above (or use Guided Judge Demo #4/#5 in the sidebar) to inspect video perception.")

    # =========================================================================
    # PAGE 4: ARCHITECTURE & RISK STATE LEGEND
    # =========================================================================
    elif active_page == "Architecture & Legend":
        st.subheader("System Architecture: PERCEIVE → PREDICT → ADVISE")
        a1, a2, a3 = st.columns(3)
        with a1:
            st.markdown(
                """
                <div class="netra-card">
                    <div class="netra-card-title">PERCEIVE</div>
                    Video detection (OpenCV MOG2 fallback / optional YOLO adapter), IoU-centroid tracking with
                    observation-age freshness, and source-isolated 4-point homography calibration.
                </div>
                """,
                unsafe_allow_html=True,
            )
        with a2:
            st.markdown(
                """
                <div class="netra-card">
                    <div class="netra-card-title">PREDICT</div>
                    SI-unit stopping sight distance, narrow-road half-sight-distance advisory speed, and 1D temporal
                    ETA-interval conflict prediction with stopped-vehicle hazard checks.
                </div>
                """,
                unsafe_allow_html=True,
            )
        with a3:
            st.markdown(
                """
                <div class="netra-card">
                    <div class="netra-card-title">ADVISE</div>
                    Stabilized 6-state SafetyStateMachine, plain-language explanations, JSON input snapshots,
                    and in-memory / CSV / JSON event history.
                </div>
                """,
                unsafe_allow_html=True,
            )

        arch_img = Path("presentation/NETRA_System_Architecture.png")
        if arch_img.exists():
            st.image(str(arch_img), caption="NETRA-SafeSpeed System Architecture (Implemented vs. Simulated vs. Proposed)", use_container_width=True)

        st.markdown("#### Risk State Legend")
        render_risk_state_legend()

        st.markdown("#### Cooperative Roadside Nodes & Prototype Scope")
        st.info(
            "**Node A & Node B** represent simulated cooperative roadside units exchanging `HazardMessage` packets. "
            "In this software prototype, wireless channel latency, packet loss, and node disconnects are **simulated in software**. "
            "Physical ESP32-S3 + 24 GHz radar + solar/LED roadside hardware is **proposed future work** (`docs/HARDWARE_ROADMAP.md`) and has not been built."
        )

        st.markdown(
            f"""
**Prototype Version:** `{__version__}` — *Not a certified traffic-control device or field-validated system.*

| Component | Current Status | Notes |
|---|---|---|
| Stopping distance & advisory speed | **Implemented** | SI-unit physics model; narrow-road half-sight-distance |
| Temporal conflict predictor | **Implemented** | 1D arrival-window overlap, not crash probability |
| Fail-safe state machine | **Implemented** | Hysteresis + immediate HIGH_RISK / SYSTEM_FAULT |
| Two-node communication | **Simulated** | Seeded latency, packet loss, TTL, skew, heartbeat |
| Video perception & calibration | **Implemented (Demo)** | OpenCV MOG2 + source-isolated 4-pt homography |
| Roadside hardware (ESP32 / radar / LED) | **Proposed only** | Not built or field-tested in this submission |
"""
        )

    # =========================================================================
    # PAGE 5: SCENARIO CONFIGURATION
    # =========================================================================
    elif active_page == "Scenario Config":
        st.subheader("Scenario Geometry & Engineering Assumptions")
        decel = effective_deceleration_mps2(road_ctx.friction_coefficient)
        st.latex(r"SSD = v \cdot t_{\text{reaction}} + \frac{v^2}{2 \cdot a_{\text{braking}}}, \quad a_{\text{braking}} = f \cdot g")
        st.caption(
            f"Current effective deceleration: `{decel:.2f} m/s²` (`f = {road_ctx.friction_coefficient:.2f}`). "
            "Note: Level-road model excludes road grade, vehicle load, ABS, and tire/brake wear."
        )

        with st.form("scenario_cfg_form"):
            sc1, sc2, sc3 = st.columns(3)
            with sc1:
                sight = st.number_input("Available Sight Distance (m)", 10.0, 300.0, float(road_ctx.available_sight_distance_m), 5.0)
                rt = st.number_input("Reaction Time (s)", 0.5, 5.0, float(road_ctx.reaction_time_s), 0.1)
            with sc2:
                fric = st.number_input("Friction Coefficient (f)", 0.1, 1.0, float(road_ctx.friction_coefficient), 0.05)
                margin = st.number_input("Extra Safety Margin (m)", 0.0, 30.0, float(road_ctx.extra_safety_margin_m), 1.0)
            with sc3:
                c_pt = st.number_input("Conflict Point (m)", 0.0, 200.0, float(road_ctx.conflict_point_m or 100.0), 5.0)
                vis_opts = ["daylight_clear", "dusk_reduced", "fog_low_visibility"]
                vis_idx = vis_opts.index(road_ctx.visibility_condition) if road_ctx.visibility_condition in vis_opts else 0
                vis = st.selectbox("Visibility Condition", vis_opts, index=vis_idx)

            if st.form_submit_button("Apply Scenario Settings", type="primary"):
                st.session_state[ctx_key] = road_ctx.model_copy(
                    update={
                        "available_sight_distance_m": float(sight),
                        "reaction_time_s": float(rt),
                        "friction_coefficient": float(fric),
                        "extra_safety_margin_m": float(margin),
                        "conflict_point_m": float(c_pt),
                        "visibility_condition": vis,
                    }
                )
                st.success("Scenario assumptions updated. Return to **Road Scenarios** or **Video Perception** to inspect updated risk.")
                st.rerun()

    # =========================================================================
    # PAGE 6: RESULTS & EVENT HISTORY
    # =========================================================================
    elif active_page == "Results & Events":
        st.subheader("Results Summary & Recorded Event History")
        st.caption(
            "Events are recorded in memory during your session when stepping through scenarios or processing video. "
            "Exported files exclude raw video frames, faces, and license plates."
        )
        records = st.session_state.event_store.records
        if not records:
            st.info(
                "No events recorded yet. Use **Guided Judge Demo** in the sidebar or click **Run Full Replay & Log** "
                "on **Road Scenarios** to populate the event log."
            )
        else:
            df_ev = pd.DataFrame(
                [
                    {
                        "Time (s)": r.timestamp_s,
                        "Scenario": r.scenario_id,
                        "Track": r.track_id or "-",
                        "State": r.state,
                        "Speed Input/Est (km/h)": r.estimated_speed_kmh,
                        "Model Advisory (km/h)": round(r.advisory_speed_kmh, 1) if r.advisory_speed_kmh else None,
                        "Stopping Dist (m)": round(r.stopping_distance_m, 1) if r.stopping_distance_m else None,
                        "Sight Dist (m)": r.available_sight_distance_m,
                        "Margin (m)": round(r.stopping_margin_m, 1) if r.stopping_margin_m else None,
                        "Confidence": round(r.confidence, 2),
                        "Primary Reason": r.reasons[0] if r.reasons else "",
                    }
                    for r in records
                ]
            )
            st.dataframe(df_ev, use_container_width=True, hide_index=True)
            d1, d2 = st.columns(2)
            with d1:
                st.download_button(
                    "Download Events CSV",
                    data=export_events_csv(records),
                    file_name="netra_events.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
            with d2:
                st.download_button(
                    "Download Events JSON",
                    data=export_events_json(records),
                    file_name="netra_events.json",
                    mime="application/json",
                    use_container_width=True,
                )


if __name__ == "__main__":
    main()
