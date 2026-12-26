"""Non-cluttered video overlay rendering for tracks and valid speed estimates."""

from __future__ import annotations

import numpy as np

from netra.perception.models import Track


def draw_overlays(
    frame_bgr: np.ndarray,
    tracks: list[Track],
    speed_by_track_kmh: dict[str, tuple[float | None, bool, str]] | None = None,
    enabled: bool = True,
) -> np.ndarray:
    """Draw bounding boxes, track IDs, direction, and valid speeds onto a frame copy."""
    if not enabled or frame_bgr is None or frame_bgr.size == 0:
        return frame_bgr

    import cv2  # type: ignore

    out = frame_bgr.copy()
    speed_map = speed_by_track_kmh or {}

    for trk in tracks:
        if not trk.bbox_history:
            continue
        x1, y1, x2, y2 = [int(v) for v in trk.bbox_history[-1]]
        conf = trk.confidence_history[-1] if trk.confidence_history else 0.0
        speed_info = speed_map.get(trk.track_id)

        valid_speed = speed_info is not None and speed_info[1] and speed_info[0] is not None
        color = (70, 200, 110) if (valid_speed and not trk.is_unstable) else (40, 175, 245)

        cv2.rectangle(out, (x1, y1), (x2, y2), color, 2)

        label = f"{trk.track_id} {trk.class_name} ({conf:.2f})"
        if valid_speed and speed_info is not None and speed_info[0] is not None:
            label += f" | {speed_info[0]:.0f} km/h"
        else:
            label += " | UNCERTAIN"

        cv2.putText(
            out,
            label,
            (x1, max(18, y1 - 8)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            color,
            2,
        )

        if trk.direction == "approaching" and trk.center_history:
            cx, cy = [int(v) for v in trk.center_history[-1]]
            cv2.arrowedLine(out, (cx, cy), (cx, min(out.shape[0] - 5, cy + 22)), color, 2)

    return out
