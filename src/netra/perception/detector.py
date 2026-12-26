"""Detector interface with Ultralytics YOLO adapter and OpenCV motion fallback."""

from __future__ import annotations

from abc import ABC, abstractmethod
import logging
from typing import Any

import numpy as np

from netra.perception.models import Detection

logger = logging.getLogger("netra.perception.detector")

ROAD_USER_CLASSES = {
    0: "person",
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}


class BaseDetector(ABC):
    """Abstract detector interface so models or sensor adapters can be swapped."""

    name: str = "base"

    @abstractmethod
    def is_available(self) -> bool:
        """Return True if the detector is ready to run."""

    @abstractmethod
    def detect(self, frame_bgr: np.ndarray, frame_id: int, timestamp_s: float) -> list[Detection]:
        """Run detection on a BGR frame."""

    def reset(self) -> None:
        """Reset internal detector state if stateful."""


class MotionContourDetector(BaseDetector):
    """Lightweight OpenCV MOG2 background-subtraction detector (no external weights)."""

    name = "opencv_mog2_motion"

    def __init__(
        self,
        min_area_px: int = 400,
        max_area_px: int = 120000,
        history: int = 120,
        var_threshold: float = 32.0,
    ) -> None:
        self.min_area_px = min_area_px
        self.max_area_px = max_area_px
        self._history = history
        self._var_threshold = var_threshold
        self._subtractor: Any = None
        self._init_subtractor()

    def _init_subtractor(self) -> None:
        try:
            import cv2  # type: ignore

            self._subtractor = cv2.createBackgroundSubtractorMOG2(
                history=self._history,
                varThreshold=self._var_threshold,
                detectShadows=False,
            )
        except Exception as exc:  # pragma: no cover
            logger.warning("Failed to initialize MOG2 subtractor: %s", exc)
            self._subtractor = None

    def is_available(self) -> bool:
        return self._subtractor is not None

    def reset(self) -> None:
        self._init_subtractor()

    def detect(self, frame_bgr: np.ndarray, frame_id: int, timestamp_s: float) -> list[Detection]:
        if self._subtractor is None or frame_bgr is None or frame_bgr.size == 0:
            return []

        import cv2  # type: ignore

        fg = self._subtractor.apply(frame_bgr)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
        fg = cv2.morphologyEx(fg, cv2.MORPH_OPEN, kernel)
        fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(fg, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detections: list[Detection] = []
        idx = 0
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < self.min_area_px or area > self.max_area_px:
                continue
            x, y, w, h = cv2.boundingRect(cnt)
            if w < 15 or h < 15:
                continue
            # Ignore top HUD text region if present
            if y + h < 50:
                continue
            idx += 1
            conf = min(0.85, 0.45 + 0.4 * min(1.0, area / 15000.0))
            detections.append(
                Detection(
                    frame_id=frame_id,
                    timestamp_s=timestamp_s,
                    bbox_xyxy=(float(x), float(y), float(x + w), float(y + h)),
                    class_name="vehicle_motion",
                    confidence=round(conf, 3),
                    detection_id=f"mog2-{frame_id}-{idx}",
                )
            )
        return detections


class UltralyticsYoloDetector(BaseDetector):
    """Optional Ultralytics YOLO adapter with graceful unavailability handling."""

    name = "ultralytics_yolo"

    def __init__(self, model_path: str = "yolov8n.pt", conf_threshold: float = 0.35) -> None:
        self.model_path = model_path
        self.conf_threshold = conf_threshold
        self._model: Any = None
        self.unavailable_reason: str | None = None
        try:
            from ultralytics import YOLO  # type: ignore

            self._model = YOLO(model_path)
        except Exception as exc:
            self.unavailable_reason = f"Ultralytics YOLO unavailable: {exc}"
            logger.info(self.unavailable_reason)

    def is_available(self) -> bool:
        return self._model is not None

    def detect(self, frame_bgr: np.ndarray, frame_id: int, timestamp_s: float) -> list[Detection]:
        if self._model is None:
            return []
        results = self._model.predict(frame_bgr, conf=self.conf_threshold, verbose=False)
        detections: list[Detection] = []
        if not results:
            return detections
        boxes = results[0].boxes
        names = getattr(self._model, "names", ROAD_USER_CLASSES)
        for idx, box in enumerate(boxes):
            cls_id = int(box.cls[0].item())
            if cls_id not in ROAD_USER_CLASSES:
                continue
            cls_name = str(names.get(cls_id, ROAD_USER_CLASSES[cls_id]))
            conf = float(box.conf[0].item())
            x1, y1, x2, y2 = [float(v) for v in box.xyxy[0].tolist()]
            detections.append(
                Detection(
                    frame_id=frame_id,
                    timestamp_s=timestamp_s,
                    bbox_xyxy=(x1, y1, x2, y2),
                    class_name=cls_name,
                    confidence=round(conf, 3),
                    detection_id=f"yolo-{frame_id}-{idx}",
                )
            )
        return detections


class UnavailableDetector(BaseDetector):
    """Explicit fallback when no detector backend can run."""

    name = "unavailable"

    def __init__(self, reason: str = "Detector disabled or unavailable.") -> None:
        self.reason = reason

    def is_available(self) -> bool:
        return False

    def detect(self, frame_bgr: np.ndarray, frame_id: int, timestamp_s: float) -> list[Detection]:
        return []


def create_detector(prefer_yolo: bool = False, model_path: str = "yolov8n.pt") -> BaseDetector:
    """Create the best available detector, falling back gracefully to OpenCV MOG2."""
    if prefer_yolo:
        yolo = UltralyticsYoloDetector(model_path=model_path)
        if yolo.is_available():
            return yolo
        logger.warning("Falling back from YOLO to OpenCV MOG2 motion detector.")

    mog2 = MotionContourDetector()
    if mog2.is_available():
        return mog2
    return UnavailableDetector("Neither YOLO nor OpenCV MOG2 is available.")
