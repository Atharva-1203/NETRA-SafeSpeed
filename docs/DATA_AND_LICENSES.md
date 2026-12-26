# Data, Models, Privacy, and Licenses

## Footage & Demo Assets

- `assets/demo_video/demo_rural_approach.mp4`: Self-contained synthetic road scene generated locally by `scripts/generate_demo_video.py`. Contains no real-world individuals, faces, or license plates.

## Software & Model Dependencies

| Component | License | Notes |
|---|---|---|
| `streamlit`, `pydantic`, `plotly`, `numpy`, `pandas`, `PyYAML`, `pytest` | Apache 2.0 / BSD / MIT | Core local runtime & testing |
| `opencv-python` | Apache 2.0 | Video I/O, MOG2 motion detector, homography |
| `ultralytics` (optional adapter) | AGPL-3.0 | Not installed by default; optional adapter only. If enabled, users must supply/verify weights and comply with AGPL-3.0. |

## Privacy

- All video processing is 100% local-first with no automatic cloud uploads.
- Session resets clear in-memory tracks and event records.
- Event exports (`CSV` / `JSON`) store numeric metrics, states, and explanations without image frames, faces, or license plates.
