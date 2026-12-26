# Architecture & Stack Decisions Log

## DEC-001: Python 3.14.2 Environment
- **Date:** 2026-12-26
- **Context:** PRD Section 4.2 recommends Python 3.11 as default unless a concrete compatibility/environment condition applies. The local development machine has Python 3.14.2 installed (`C:\Users\Atharva\AppData\Local\Programs\Python\Python314\python.exe`) with no Python 3.11 installation present.
- **Decision:** Use Python 3.14.2 inside a local `.venv` virtual environment, and verify all pinned/bounded dependencies (`streamlit`, `pydantic`, `PyYAML`, `numpy`, `pandas`, `plotly`, `pytest`) against Python 3.14.2.
- **Impact:** Dependency bounds in `requirements.txt` allow compatible 2.x/1.x releases for Python 3.14 wheels. Will re-verify `opencv-python` and `ultralytics` compatibility in Phase 4.

## DEC-002: Phased Dependency Installation
- **Date:** 2026-12-26
- **Context:** Phase 0 requires launching the app shell and logging infrastructure without prematurely coupling perception/CV libraries.
- **Decision:** Install core UI, schema, config, numeric, and test dependencies in Phase 0; defer `opencv-python` and `ultralytics` to Phase 4 when video perception is implemented.
