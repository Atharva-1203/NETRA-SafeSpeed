# NETRA-SafeSpeed — Final Submission Package Index

- **Project Name:** NETRA-SafeSpeed (*Networked Early Threat Recognition & Road-risk Advisory — SafeSpeed*)
- **Hackathon:** IIT Madras Road Safety Hackathon 2027
- **GitHub Repository:** https://github.com/Atharva-1203/NETRA-SafeSpeed
- **Prototype Status:** Software-first proof of concept (`Prototype — not for real-road deployment`). Real-world field validation remains unperformed; physical hardware is proposed only.

## Authoritative Presentation Assets
- **Pitch Deck (5 Slides):** [NETRA_SafeSpeed_Hackathon_Pitch.pptx](../../presentation/NETRA_SafeSpeed_Hackathon_Pitch.pptx)
- **System Architecture Diagram:** [NETRA_System_Architecture.png](../../presentation/NETRA_System_Architecture.png)

## Included Submission Documents (`submission/final/`)
1. [SUBMISSION_NARRATIVE.md](SUBMISSION_NARRATIVE.md) — 23-section technical & impact narrative
2. [DEMO_SCRIPT_FINAL.md](DEMO_SCRIPT_FINAL.md) — 2-minute live demo script & backup plan
3. [TEST_PLAN.md](TEST_PLAN.md) — Test coverage & verified execution report (`72 passed`)
4. [HACKATHON_READINESS_REPORT.md](HACKATHON_READINESS_REPORT.md) — Implementation & readiness summary
5. [LIMITATIONS.md](LIMITATIONS.md) — Honest limitations & Implemented vs. Simulated vs. Proposed status
6. [FINAL_SUBMISSION_CHECKLIST.md](FINAL_SUBMISSION_CHECKLIST.md) — Pre-submission verification checklist
7. [FINAL_RELEASE_AUDIT.md](FINAL_RELEASE_AUDIT.md) — Final release audit & verification evidence

## Demo Recording Instructions (2–3 Minutes)
1. Ensure the synthetic MP4 fixture is generated:
   ```powershell
   .\.venv\Scripts\python.exe scripts\generate_demo_video.py
   ```
2. Launch the dashboard:
   ```powershell
   .\scripts\run_app.bat
   ```
3. Open `http://localhost:8501` in a 16:9 browser window (1280×720 or 1920×1080) and record Stages 1–4 from [DEMO_SCRIPT_FINAL.md](DEMO_SCRIPT_FINAL.md) (Scenario A → Scenario B → Scenario C → Calibrated/Uncalibrated Video Perception + CSV Export).
