# Camera Calibration Guide

## Why Calibration is Required

Image pixel displacement is perspective-distorted and varies with depth. Raw pixel motion **must never** be presented as $\text{km/h}$.

## Planar Homography Method

1. Select 4 or more non-collinear reference points on the road plane in the video frame.
2. Provide corresponding world coordinates $(X, Y)$ in metres on the ground plane.
3. `build_homography_calibration()` computes a $3\times 3$ homography matrix using OpenCV and stores the exact `(image_width, image_height)`.

## Quality, Source Isolation & Validity Rules

- **Source-tag isolation:** Every `SceneCalibration` carries a `source_tag` (e.g., `synthetic_road_scene`). `validate_calibration_for_frame()` rejects synthetic calibration if applied to `bundled_demo_clip`, `local_video`, or `webcam` frames—even if their resolution happens to be `800x450`.
- **Resolution check:** If frame dimensions change, calibration automatically becomes `INVALID` and requires re-calibration.
- **Quality levels:** `HIGH` and `MEDIUM` enable physics-based speed estimation (`MEDIUM` is labeled approximate). `LOW` and `INVALID` disable speed-based physics alerts and mark motion as `SPEED UNCERTAIN` / `DATA_UNCERTAIN`.
