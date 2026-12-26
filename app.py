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
    render_advisory_banner,
    render_metric_cards,
    render_node_card,
    render_provenance_banner,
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


def _init_session_state() -> None:
    if "step_idx" not in st.session_state:
        st.session_state.step_idx = 0
    if "event_store" not in st.session_state:
        st.session_state.event_store = EventStore()
    if "video_speed_mps" not in st.session_state:
        st.session_state.video_speed_mps = 12.0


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
            fps=10.0, duration_s=5.0, speed_mps=st.session_state.video_speed_mps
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


def main() -> None:
    st.set_page_config(
        page_title="NETRA-SafeSpeed",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    _init_session_state()

    scenarios = discover_scenarios("config")
    if not scenarios:
        st.error("No demo scenario YAML files found in `config/`.")
        return

    # Sidebar: Mode & Scenario selection
    with st.sidebar:
        st.header("Control Panel")
        mode = st.radio(
            "Operating Mode",
            ["Scenario Simulation", "Video Perception"],
            help="Switch between deterministic multi-node scenario replay and video perception.",
        )

        scenario_ids = list(scenarios.keys())
        selected_id = st.selectbox("Demo Scenario", scenario_ids, index=0)
        base_cfg = load_scenario_config(scenarios[selected_id])

        st.divider()
        st.subheader("Node Fault & Channel Controls")
        force_fault = st.checkbox(
            "Simulate Node B Disconnect (at t=3.0s)",
            value=(base_cfg.node_simulation.node_b_disconnect_at_s is not None),
        )
        packet_loss = st.slider(
            "Simulated Packet Loss",
            min_value=0.0,
            max_value=0.5,
            value=float(base_cfg.node_simulation.packet_loss_prob),
            step=0.05,
        )

        if st.button("Reset Session & Events", use_container_width=True):
            st.session_state.step_idx = 0
            st.session_state.event_store.clear()
            st.rerun()

    # Editable RoadContext overrides in Scenario Configuration tab (persisted per scenario)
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

    # Clamp step index
    if st.session_state.step_idx >= len(steps):
        st.session_state.step_idx = len(steps) - 1
    current_step = steps[st.session_state.step_idx]
    current_risk = current_step.risk_result

    # Active video result (only used when Operating Mode == Video Perception)
    pipe_out: VideoPipelineOutput | None = st.session_state.get("video_pipe_out")
    video_err: str | None = st.session_state.get("video_last_error")
    active_video_risk = None
    if pipe_out and pipe_out.frames:
        v_idx = min(
            st.session_state.get("video_frame_idx", len(pipe_out.frames) - 1),
            len(pipe_out.frames) - 1,
        )
        active_video_risk = pipe_out.frames[v_idx].risk_result

    # Header (strictly separated by active mode)
    h1, h2, h3, h4 = st.columns([3.0, 1.3, 1.3, 1.4])
    with h1:
        st.title("NETRA-SafeSpeed")
        if mode == "Scenario Simulation":
            st.caption(
                f"Scenario: **{edited_cfg.name}** | Prototype — not for real-road deployment"
            )
        else:
            st.caption(
                "Mode: **Single-Vehicle Video Perception** | Prototype — not for real-road deployment"
            )
    with h2:
        st.metric("System Mode", "SIMULATION" if mode == "Scenario Simulation" else "VIDEO")
    with h3:
        if mode == "Scenario Simulation":
            st.metric("System Health", current_risk.state.value)
        elif video_err:
            st.metric("System Health", "SYSTEM_FAULT")
        elif active_video_risk is not None:
            st.metric("System Health", active_video_risk.state.value)
        else:
            st.metric("System Health", "DATA_UNCERTAIN")
    with h4:
        if mode == "Scenario Simulation":
            st.metric("Sim Time", f"{current_step.sim_time_s:.1f} s / {edited_cfg.duration_s:.1f} s")
        else:
            t_txt = f"{active_video_risk.timestamp_s:.1f} s" if active_video_risk is not None else "Not Run"
            st.metric("Video Time", t_txt)

    tabs = st.tabs(
        [
            "Live / Replay",
            "Risk Analysis",
            "Node Simulation",
            "Scenario Configuration",
            "Event History",
            "About / Limitations",
        ]
    )

    # TAB 1: LIVE / REPLAY
    with tabs[0]:
        if mode == "Scenario Simulation":
            c_prev, c_next, c_log, c_slider = st.columns([1, 1, 1.4, 4])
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
            with c_log:
                if st.button("Run Full Replay & Log", use_container_width=True):
                    st.session_state.event_store.clear()
                    for s in steps:
                        st.session_state.event_store.record(s.risk_result, edited_cfg.scenario_id)
                    st.session_state.step_idx = len(steps) - 1
                    st.rerun()
            with c_slider:
                new_idx = st.slider(
                    "Replay Step",
                    min_value=0,
                    max_value=len(steps) - 1,
                    value=st.session_state.step_idx,
                    label_visibility="collapsed",
                )
                if new_idx != st.session_state.step_idx:
                    st.session_state.step_idx = new_idx
                    st.rerun()

            render_provenance_banner(
                provenance_label="SYNTHETIC SCENARIO",
                calibration_note="Exact scenario coordinates (not camera-derived).",
                scope_note="Cooperative two-node conflict & stopping-distance simulation.",
            )

            col_scene, col_state = st.columns([1.4, 1.0])
            with col_scene:
                st.subheader("Road Corridor Schematic (Synthetic Scenario)")
                fig = build_road_schematic_figure(
                    road_ctx,
                    current_step.vehicle_positions_m,
                    current_risk.stopping_distance_m,
                )
                st.plotly_chart(fig, use_container_width=True)
                st.caption(
                    "Synthetic scenario visualization: positions and speeds are scenario inputs, not live camera measurements."
                )
            with col_state:
                render_advisory_banner(current_risk)
                render_why_this_alert(current_risk)

            render_metric_cards(current_risk, speed_source="Simulated")

            st.subheader("Active Scenario Vehicles")
            veh_rows = [
                {
                    "Vehicle ID": v.vehicle_id,
                    "Node": v.node_id,
                    "Class": v.class_name,
                    "Position (m)": round(current_step.vehicle_positions_m.get(v.vehicle_id, v.initial_position_m), 1),
                    "Speed (km/h)": round(v.speed_mps * 3.6, 1),
                    "Direction": "Approach A (+1)" if v.direction > 0 else "Approach B (-1)",
                    "Source": "Synthetic Scenario",
                }
                for v in edited_cfg.vehicles
            ]
            st.dataframe(pd.DataFrame(veh_rows), use_container_width=True, hide_index=True)

        else:
            st.subheader("Video Perception Pipeline")
            vc1, vc2, vc3, vc4 = st.columns([2, 1.5, 1, 1])
            with vc1:
                src_kind = st.selectbox(
                    "Video Source",
                    [
                        "Synthetic Road Scene (Calibrated Demo)",
                        "Bundled Demo Clip (demo_rural_approach.mp4)",
                        "Local Video File",
                        "Webcam (Finite Capture / Replay)",
                    ],
                )
            with vc2:
                use_cal = st.checkbox("Use Synthetic 800x450 Calibration", value=True)
                show_ov = st.checkbox("Show Overlays", value=True)
            with vc3:
                file_path = st.text_input("Local File Path", value="assets/demo_video/demo_rural_approach.mp4")
            with vc4:
                cam_idx = int(st.number_input("Webcam Index", min_value=0, max_value=5, value=0))

            if src_kind == "Synthetic Road Scene (Calibrated Demo)":
                st.session_state.video_speed_mps = st.slider(
                    "Synthetic Vehicle Speed (m/s)", 4.0, 22.0, float(st.session_state.video_speed_mps), 1.0
                )

            if st.button("Process Video Sequence", type="primary"):
                t0 = time.perf_counter()
                pipe_out = _run_video_demo_clip(
                    src_kind, file_path, cam_idx, use_cal, road_ctx, show_ov
                )
                elapsed = time.perf_counter() - t0
                if pipe_out.error:
                    st.session_state.video_pipe_out = None
                    st.session_state.video_last_error = pipe_out.error
                    st.error(f"Video source error: {pipe_out.error}. Switch to Synthetic Road Scene or Scenario Simulation.")
                elif not pipe_out.frames:
                    st.session_state.video_pipe_out = None
                    st.session_state.video_last_error = "No frames were read from the video source."
                    st.warning("No frames were read from the video source.")
                else:
                    st.session_state.video_last_error = None
                    st.session_state.video_pipe_out = pipe_out
                    st.session_state.video_frame_idx = len(pipe_out.frames) - 1
                    st.session_state.video_proc_fps = len(pipe_out.frames) / max(0.01, elapsed)
                    for f_res in pipe_out.frames[::5]:
                        st.session_state.event_store.record(f_res.risk_result, f"video_{road_ctx.scenario_id}")

            pipe_out = st.session_state.get("video_pipe_out")
            if pipe_out and pipe_out.frames:
                render_provenance_banner(
                    provenance_label=pipe_out.provenance_label,
                    calibration_note=f"{pipe_out.calibration_status.value} — {pipe_out.calibration_note}",
                    scope_note="Single-vehicle stopping-distance & advisory-speed demo (cooperative 2-node conflict is in Scenario Simulation).",
                )
                f_idx = st.slider("Frame", 0, len(pipe_out.frames) - 1, len(pipe_out.frames) - 1)
                st.session_state.video_frame_idx = f_idx
                f_res = pipe_out.frames[f_idx]
                c_img, c_info = st.columns([1.4, 1.0])
                with c_img:
                    st.image(f_res.rgb_frame, caption=f"Frame {f_idx} | Detector: {pipe_out.detector_name} | Processing FPS: {st.session_state.get('video_proc_fps', 0.0):.1f}", use_container_width=True)
                with c_info:
                    render_advisory_banner(f_res.risk_result)
                    render_why_this_alert(f_res.risk_result)
                render_metric_cards(f_res.risk_result, speed_source="Estimated")
                if f_res.track_rows:
                    st.dataframe(pd.DataFrame(f_res.track_rows), use_container_width=True, hide_index=True)

    # TAB 2: RISK ANALYSIS
    with tabs[1]:
        st.subheader("Physics-Informed Stopping Distance & Advisory Speed")
        decel = effective_deceleration_mps2(road_ctx.friction_coefficient)
        st.latex(r"SSD = v \cdot t_{\text{reaction}} + \frac{v^2}{2 \cdot a_{\text{braking}}}, \quad a_{\text{braking}} = f \cdot g")
        st.markdown(
            f"- **Reaction time ($t$):** `{road_ctx.reaction_time_s:.2f} s`\n"
            f"- **Friction coefficient ($f$):** `{road_ctx.friction_coefficient:.2f}` "
            f"(effective deceleration `{decel:.2f} m/s²`)\n"
            f"- **Extra safety margin:** `{road_ctx.extra_safety_margin_m:.1f} m`"
        )
        if mode == "Video Perception":
            if active_video_risk is not None:
                st.caption("Showing **Video Perception** result (active frame).")
                st.plotly_chart(build_ssd_comparison_figure(active_video_risk), use_container_width=True)
            else:
                st.info("No active video sequence processed yet. Process a video in Live / Replay to inspect video-derived stopping distance.")
        else:
            st.caption("Showing **Scenario Simulation** result (active replay step).")
            st.plotly_chart(build_ssd_comparison_figure(current_risk), use_container_width=True)
        st.info(
            "**Model Limitations:** Level-road approximation only. Does not model road grade, "
            "tire/brake wear, vehicle load, ABS, wet/gravel micro-texture, or driver distraction."
        )

    # TAB 3: NODE SIMULATION
    with tabs[2]:
        st.subheader("Two-Node Roadside Communication Simulation (Software-Simulated)")
        if mode == "Video Perception":
            st.info(
                "Two-node roadside communication simulation is inactive in **Video Perception** mode. "
                "Switch **Operating Mode** to **Scenario Simulation** in the sidebar to inspect simulated Node A / Node B."
            )
        else:
            nc1, nc2 = st.columns(2)
            with nc1:
                render_node_card("Node A (Approach A)", current_step.node_a_health, current_step.node_a_age_s)
            with nc2:
                render_node_card("Node B (Approach B)", current_step.node_b_health, current_step.node_b_age_s)

            st.markdown("**Recent Simulated Channel & Freshness Events:**")
            ev_rows = [
                {
                    "Time (s)": e.sim_time_s,
                    "Node": e.source_node_id,
                    "Seq": e.sequence_number,
                    "Status": e.status,
                    "Latency (ms)": round(e.latency_ms, 1) if e.latency_ms is not None else None,
                    "Detail": e.detail,
                }
                for e in comm_events[-30:]
            ]
            st.dataframe(pd.DataFrame(ev_rows), use_container_width=True, hide_index=True)

    # TAB 4: SCENARIO CONFIGURATION
    with tabs[3]:
        st.subheader("Scenario Geometry & Engineering Assumptions")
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

            if st.form_submit_button("Apply Scenario Settings"):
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
                st.success("Scenario assumptions updated.")
                st.rerun()

    # TAB 5: EVENT HISTORY
    with tabs[4]:
        st.subheader("Recorded Event History & Export")
        records = st.session_state.event_store.records
        if not records:
            st.info("No events recorded yet. Click 'Next Step' or 'Run Full Replay & Log' in Live / Replay.")
        else:
            df_ev = pd.DataFrame(
                [
                    {
                        "Time (s)": r.timestamp_s,
                        "Scenario": r.scenario_id,
                        "Track": r.track_id or "-",
                        "State": r.state,
                        "Speed (km/h)": r.estimated_speed_kmh,
                        "Advisory (km/h)": round(r.advisory_speed_kmh, 1) if r.advisory_speed_kmh else None,
                        "Margin (m)": round(r.stopping_margin_m, 1) if r.stopping_margin_m else None,
                        "Reason": r.reasons[0] if r.reasons else "",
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

    # TAB 6: ABOUT / LIMITATIONS
    with tabs[5]:
        st.subheader("About NETRA-SafeSpeed & Honest Limitations")
        st.warning("Prototype — not for real-road deployment.")
        st.markdown(
            f"""
**Version:** `{__version__}`

NETRA-SafeSpeed demonstrates an explainable, physics-informed advisory workflow that combines
estimated approach speed, available sight distance, stopping-distance margin, and predicted
conflict-arrival overlap, with simulated cooperative roadside nodes and explicit uncertainty handling.

| Component | Current Status | Notes |
|---|---|---|
| Stopping distance & advisory speed | **Implemented** | SI-unit physics model, unit-tested |
| Temporal conflict predictor | **Implemented** | 1D arrival-window overlap, not crash probability |
| Fail-safe state machine | **Implemented** | No guaranteed-safe green state; hysteresis |
| Two-node communication | **Simulated** | Seeded latency, packet loss, TTL, heartbeat timeout |
| Video perception & calibration | **Implemented (Demo)** | OpenCV MOG2 + optional YOLO; 4-pt homography |
| Roadside hardware (ESP32 / radar / LED) | **Proposed only** | Not built or field-tested in this submission |
"""
        )


if __name__ == "__main__":
    main()
