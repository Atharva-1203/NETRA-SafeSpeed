"""Video source abstractions for file, webcam, and synthetic road scenes."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import numpy as np


class VideoSource(ABC):
    """Abstract video source interface (PRD Section 6.1)."""

    @abstractmethod
    def open(self) -> tuple[bool, str]:
        """Open the video source. Returns (success, message)."""

    @abstractmethod
    def read_frame(self) -> tuple[bool, np.ndarray | None, float]:
        """Read next frame. Returns (ok, frame_bgr, timestamp_s)."""

    @abstractmethod
    def get_timestamp(self) -> float:
        """Return current timestamp in seconds."""

    @abstractmethod
    def get_fps(self) -> float:
        """Return nominal FPS of the source."""

    @abstractmethod
    def is_live(self) -> bool:
        """Return True if live camera stream."""

    @abstractmethod
    def close(self) -> None:
        """Release underlying resources."""


class FileVideoSource(VideoSource):
    """Local video file reader using OpenCV."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._cap: Any = None
        self._fps: float = 24.0
        self._frame_idx: int = 0
        self._timestamp_s: float = 0.0

    def open(self) -> tuple[bool, str]:
        if not self.path.exists():
            return False, f"Video file not found: {self.path}"
        try:
            import cv2  # type: ignore

            cap = cv2.VideoCapture(str(self.path))
            if not cap.isOpened():
                return False, f"Unable to open video file: {self.path}"
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            self._fps = fps if fps > 1.0 else 24.0
            self._cap = cap
            self._frame_idx = 0
            self._timestamp_s = 0.0
            return True, f"Opened {self.path.name} ({self._fps:.1f} FPS)"
        except Exception as exc:
            return False, f"OpenCV error opening video: {exc}"

    def read_frame(self) -> tuple[bool, np.ndarray | None, float]:
        if self._cap is None:
            return False, None, self._timestamp_s
        ok, frame = self._cap.read()
        if not ok or frame is None:
            return False, None, self._timestamp_s
        self._timestamp_s = self._frame_idx / self._fps
        self._frame_idx += 1
        return True, frame, self._timestamp_s

    def get_timestamp(self) -> float:
        return self._timestamp_s

    def get_fps(self) -> float:
        return self._fps

    def is_live(self) -> bool:
        return False

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class WebcamVideoSource(VideoSource):
    """Webcam capture wrapper with graceful failure if no device is available."""

    def __init__(self, index: int = 0, fps_fallback: float = 20.0) -> None:
        self.index = index
        self._fps = fps_fallback
        self._cap: Any = None
        self._frame_idx = 0
        self._timestamp_s = 0.0

    def open(self) -> tuple[bool, str]:
        try:
            import cv2  # type: ignore

            cap = cv2.VideoCapture(self.index)
            if not cap.isOpened():
                cap.release()
                return False, f"Webcam index {self.index} is not available."
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 0.0)
            if fps > 1.0:
                self._fps = fps
            self._cap = cap
            self._frame_idx = 0
            self._timestamp_s = 0.0
            return True, f"Opened webcam {self.index}"
        except Exception as exc:
            return False, f"Webcam error: {exc}"

    def read_frame(self) -> tuple[bool, np.ndarray | None, float]:
        if self._cap is None:
            return False, None, self._timestamp_s
        ok, frame = self._cap.read()
        if not ok or frame is None:
            return False, None, self._timestamp_s
        self._timestamp_s = self._frame_idx / self._fps
        self._frame_idx += 1
        return True, frame, self._timestamp_s

    def get_timestamp(self) -> float:
        return self._timestamp_s

    def get_fps(self) -> float:
        return self._fps

    def is_live(self) -> bool:
        return True

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class SyntheticRoadVideoSource(VideoSource):
    """Generates a deterministic synthetic perspective road scene (800x450) for demos & tests."""

    def __init__(
        self,
        width: int = 800,
        height: int = 450,
        fps: float = 15.0,
        duration_s: float = 10.0,
        speed_mps: float = 10.0,
    ) -> None:
        self.width = width
        self.height = height
        self._fps = fps
        self.duration_s = duration_s
        self.speed_mps = speed_mps
        self._frame_idx = 0
        self._timestamp_s = 0.0
        self._opened = False

    def open(self) -> tuple[bool, str]:
        self._frame_idx = 0
        self._timestamp_s = 0.0
        self._opened = True
        return True, f"Synthetic road scene ({self.width}x{self.height} @ {self._fps:.0f} FPS)"

    def read_frame(self) -> tuple[bool, np.ndarray | None, float]:
        if not self._opened:
            return False, None, self._timestamp_s
        t = self._frame_idx / self._fps
        if t > self.duration_s:
            return False, None, self._timestamp_s

        import cv2  # type: ignore

        frame = np.full((self.height, self.width, 3), (36, 44, 38), dtype=np.uint8)
        # Sky / horizon
        frame[:120, :] = (65, 55, 48)
        # Road trapezoid (perspective)
        road_poly = np.array(
            [[310, 120], [490, 120], [720, self.height], [80, self.height]],
            dtype=np.int32,
        )
        cv2.fillPoly(frame, [road_poly], (68, 70, 74))
        # Center dashed line
        for y in range(135, self.height, 40):
            cv2.line(frame, (400, y), (400, min(self.height, y + 20)), (210, 210, 210), 2)

        # Synthetic vehicle moving at constant world speed along center lane (0m to 80m)
        world_y = min(80.0, self.speed_mps * t)
        # Exact perspective projection matching default_synthetic_calibration():
        # Road trapezoid: y=145 (half-width 90px -> 0m) to y=425 (half-width 300px -> 80m).
        # Under planar homography, w(y_w) scales inversely with width: 90/300 = 0.3 at 80m.
        scale_ratio = 90.0 / 300.0
        denom = (80.0 - world_y) + world_y * scale_ratio
        y_ground = int(round((145.0 * (80.0 - world_y) + 425.0 * world_y * scale_ratio) / denom))
        frac = (y_ground - 145) / 280.0
        box_w = int(34 + frac * 70)
        box_h = int(24 + frac * 50)
        x1 = int(400 - box_w // 2)
        y1 = max(120, y_ground - box_h)
        cv2.rectangle(frame, (x1, y1), (x1 + box_w, y_ground), (40, 140, 230), -1)
        cv2.rectangle(frame, (x1, y1), (x1 + box_w, y_ground), (230, 240, 250), 2)
        cv2.putText(
            frame,
            f"SYNTHETIC DEMO t={t:.1f}s",
            (18, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (220, 235, 245),
            2,
        )

        self._timestamp_s = t
        self._frame_idx += 1
        return True, frame, t

    def get_timestamp(self) -> float:
        return self._timestamp_s

    def get_fps(self) -> float:
        return self._fps

    def is_live(self) -> bool:
        return False

    def close(self) -> None:
        self._opened = False
