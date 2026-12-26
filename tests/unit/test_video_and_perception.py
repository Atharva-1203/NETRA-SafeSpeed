"""Tests for video sources, detector fallback, tracker, and overlay rendering."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from netra.perception.detector import MotionContourDetector, UnavailableDetector, create_detector
from netra.perception.models import Detection
from netra.perception.tracker import SimpleTracker
from netra.video.overlay import draw_overlays
from netra.video.source import FileVideoSource, SyntheticRoadVideoSource


def test_file_video_source_missing_file_fails_gracefully() -> None:
    src = FileVideoSource("assets/demo_video/does_not_exist.mp4")
    ok, msg = src.open()
    assert ok is False
    assert "not found" in msg.lower()


def test_synthetic_video_source_and_mog2_tracker_pipeline() -> None:
    src = SyntheticRoadVideoSource(fps=10.0, duration_s=4.0, speed_mps=10.0)
    ok, _ = src.open()
    assert ok is True

    detector = create_detector(prefer_yolo=False)
    assert isinstance(detector, MotionContourDetector)
    assert detector.is_available() is True

    tracker = SimpleTracker()
    last_frame = None
    seen_tracks = 0
    while True:
        ok_f, frame, ts = src.read_frame()
        if not ok_f or frame is None:
            break
        last_frame = frame
        dets = detector.detect(frame, int(round(ts * 10)), ts)
        tracks = tracker.update(dets, ts)
        seen_tracks = max(seen_tracks, len(tracks))

    src.close()
    assert last_frame is not None
    assert seen_tracks >= 1

    overlay = draw_overlays(last_frame, tracks, enabled=True)
    assert overlay.shape == last_frame.shape


def test_file_video_source_reads_generated_demo_clip() -> None:
    clip = ROOT_DIR / "assets" / "demo_video" / "demo_rural_approach.mp4"
    src = FileVideoSource(clip)
    ok, _ = src.open()
    assert ok is True
    ok_f, frame, ts = src.read_frame()
    assert ok_f is True and frame is not None and ts == 0.0
    src.close()


def test_tracker_expires_stale_tracks_and_resets() -> None:
    tracker = SimpleTracker(stale_timeout_s=1.0)
    det = Detection(
        frame_id=0,
        timestamp_s=0.0,
        bbox_xyxy=(100.0, 100.0, 150.0, 150.0),
        class_name="car",
        confidence=0.9,
        detection_id="d0",
    )
    tracks = tracker.update([det], timestamp_s=0.0)
    assert len(tracks) == 1
    assert tracks[0].missed_frames == 0

    # Temporary occlusion (< stale_timeout_s): track retained, last_seen_timestamp_s NOT overwritten
    tracks_occl = tracker.update([], timestamp_s=0.5)
    assert len(tracks_occl) == 1
    assert tracks_occl[0].missed_frames == 1
    assert tracks_occl[0].last_seen_timestamp_s == 0.0

    # Track recovery when re-detected before stale_timeout_s
    det_rec = Detection(
        frame_id=2,
        timestamp_s=0.8,
        bbox_xyxy=(105.0, 105.0, 155.0, 155.0),
        class_name="car",
        confidence=0.9,
        detection_id="d2",
    )
    tracks_rec = tracker.update([det_rec], timestamp_s=0.8)
    assert len(tracks_rec) == 1
    assert tracks_rec[0].missed_frames == 0
    assert tracks_rec[0].last_seen_timestamp_s == 0.8

    # No detections for > stale_timeout_s -> track expired
    tracks_after = tracker.update([], timestamp_s=2.5)
    assert len(tracks_after) == 0

    tracker.update([det], timestamp_s=3.0)
    tracker.reset()
    assert tracker.update([], timestamp_s=3.1) == []


def test_unavailable_detector_returns_empty() -> None:
    det = UnavailableDetector("test")
    assert det.is_available() is False
    assert det.detect(None, 0, 0.0) == []  # type: ignore[arg-type]
