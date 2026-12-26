"""Simple IoU + centroid multi-object tracker with stale expiry and jump filtering."""

from __future__ import annotations

import math

from netra.perception.models import Detection, Track


def _bbox_center(bbox: tuple[float, float, float, float]) -> tuple[float, float]:
    x1, y1, x2, y2 = bbox
    return ((x1 + x2) / 2.0, (y1 + y2) / 2.0)


def _bbox_ground_point(bbox: tuple[float, float, float, float]) -> tuple[float, float]:
    x1, _, x2, y2 = bbox
    return ((x1 + x2) / 2.0, y2)


def _iou(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)
    iw = max(0.0, ix2 - ix1)
    ih = max(0.0, iy2 - iy1)
    inter = iw * ih
    if inter <= 0.0:
        return 0.0
    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


class SimpleTracker:
    """Associates detections across frames using IoU and centroid proximity."""

    def __init__(
        self,
        max_distance_px: float = 90.0,
        max_jump_px: float = 160.0,
        stale_timeout_s: float = 1.5,
        max_history_len: int = 120,
    ) -> None:
        self.max_distance_px = max_distance_px
        self.max_jump_px = max_jump_px
        self.stale_timeout_s = stale_timeout_s
        self.max_history_len = max_history_len
        self._next_id = 1
        self._tracks: dict[str, Track] = {}

    def reset(self) -> None:
        """Clear all active tracks."""
        self._next_id = 1
        self._tracks.clear()

    def update(self, detections: list[Detection], timestamp_s: float) -> list[Track]:
        """Update tracks with new frame detections and expire stale tracks."""
        matched_track_ids: set[str] = set()
        matched_det_indices: set[int] = set()

        # Greedy matching by combined IoU and inverse distance
        candidates: list[tuple[float, str, int]] = []
        for tid, trk in self._tracks.items():
            last_bbox = trk.bbox_history[-1]
            last_center = trk.center_history[-1]
            for idx, det in enumerate(detections):
                det_center = _bbox_center(det.bbox_xyxy)
                dist = math.hypot(det_center[0] - last_center[0], det_center[1] - last_center[1])
                if dist > self.max_jump_px:
                    continue
                iou_val = _iou(last_bbox, det.bbox_xyxy)
                if iou_val > 0.1 or dist <= self.max_distance_px:
                    score = iou_val + max(0.0, 1.0 - dist / max(1.0, self.max_distance_px))
                    candidates.append((score, tid, idx))

        candidates.sort(key=lambda item: item[0], reverse=True)
        for _, tid, det_idx in candidates:
            if tid in matched_track_ids or det_idx in matched_det_indices:
                continue
            matched_track_ids.add(tid)
            matched_det_indices.add(det_idx)
            self._append_detection(self._tracks[tid], detections[det_idx], timestamp_s)

        # Create new tracks for unmatched detections
        for idx, det in enumerate(detections):
            if idx in matched_det_indices:
                continue
            tid = f"T{self._next_id}"
            self._next_id += 1
            center = _bbox_center(det.bbox_xyxy)
            ground = _bbox_ground_point(det.bbox_xyxy)
            self._tracks[tid] = Track(
                track_id=tid,
                class_name=det.class_name,
                bbox_history=[det.bbox_xyxy],
                center_history=[center],
                ground_point_history=[ground],
                timestamp_history=[timestamp_s],
                confidence_history=[det.confidence],
                last_seen_timestamp_s=timestamp_s,
                missed_frames=0,
                tracking_quality=det.confidence,
                direction=None,
                is_stale=False,
                is_unstable=False,
            )

        # Update unmatched tracks and expire stale ones
        expired: list[str] = []
        for tid, trk in self._tracks.items():
            if tid not in matched_track_ids and trk.last_seen_timestamp_s < timestamp_s:
                trk.missed_frames += 1
                age = timestamp_s - trk.last_seen_timestamp_s
                if age > self.stale_timeout_s:
                    trk.is_stale = True
                    expired.append(tid)
                else:
                    trk.tracking_quality = max(0.1, trk.tracking_quality * 0.85)

        for tid in expired:
            del self._tracks[tid]

        return list(self._tracks.values())

    def _append_detection(self, trk: Track, det: Detection, timestamp_s: float) -> None:
        center = _bbox_center(det.bbox_xyxy)
        ground = _bbox_ground_point(det.bbox_xyxy)
        prev_center = trk.center_history[-1]
        jump = math.hypot(center[0] - prev_center[0], center[1] - prev_center[1])

        trk.bbox_history.append(det.bbox_xyxy)
        trk.center_history.append(center)
        trk.ground_point_history.append(ground)
        trk.timestamp_history.append(timestamp_s)
        trk.confidence_history.append(det.confidence)
        trk.last_seen_timestamp_s = timestamp_s
        trk.missed_frames = 0
        trk.is_stale = False

        if jump > self.max_distance_px:
            trk.is_unstable = True
            trk.tracking_quality = min(trk.tracking_quality, 0.35)
        else:
            trk.is_unstable = False
            trk.tracking_quality = min(1.0, 0.7 * trk.tracking_quality + 0.3 * det.confidence)

        if len(trk.center_history) >= 3:
            dy = trk.center_history[-1][1] - trk.center_history[-3][1]
            if dy > 4.0:
                trk.direction = "approaching"
            elif dy < -4.0:
                trk.direction = "receding"
            else:
                dx = trk.center_history[-1][0] - trk.center_history[-3][0]
                if abs(dx) > 4.0:
                    trk.direction = "lateral_right" if dx > 0 else "lateral_left"

        # Bound history size
        if len(trk.bbox_history) > self.max_history_len:
            trk.bbox_history = trk.bbox_history[-self.max_history_len :]
            trk.center_history = trk.center_history[-self.max_history_len :]
            trk.ground_point_history = trk.ground_point_history[-self.max_history_len :]
            trk.timestamp_history = trk.timestamp_history[-self.max_history_len :]
            trk.confidence_history = trk.confidence_history[-self.max_history_len :]
