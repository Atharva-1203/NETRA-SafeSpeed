"""Generate a small self-contained synthetic demo MP4 clip for FileVideoSource."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT_DIR / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import cv2  # type: ignore

from netra.video.source import SyntheticRoadVideoSource


def main() -> None:
    out_path = ROOT_DIR / "assets" / "demo_video" / "demo_rural_approach.mp4"
    out_path.parent.mkdir(parents=True, exist_ok=True)

    src = SyntheticRoadVideoSource(width=800, height=450, fps=15.0, duration_s=6.0, speed_mps=12.0)
    src.open()
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_path), fourcc, 15.0, (800, 450))
    if not writer.isOpened():
        src.close()
        raise RuntimeError(f"Failed to open VideoWriter for {out_path}")
    frames_written = 0
    while True:
        ok, frame, _ = src.read_frame()
        if not ok or frame is None:
            break
        writer.write(frame)
        frames_written += 1
    writer.release()
    src.close()
    if frames_written == 0 or not out_path.exists() or out_path.stat().st_size == 0:
        raise RuntimeError(f"Demo video generation failed or produced empty file: {out_path}")
    print(f"Generated {out_path} ({frames_written} frames, {out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
