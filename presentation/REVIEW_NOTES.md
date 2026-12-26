# NETRA deck: review notes

## Design rationale
Problem, idea, pipeline, differentiation, evidence. Navy opens and closes; teal = system flow, amber = caution, red = hazard. Diagrams are editable shapes; the one image is a real dashboard capture.

## Checked against source (commit d043f6a)
- 72/72 pytest tests pass (re-run).
- Synthetic video: median speed within 1.0 m/s at 5, 10, 12, 16, 20 m/s (test assertion).
- SSD = v·t + v²/(2·μ·g); advisory speed is its inverse after the extra margin.
- Usable sight is halved when road width < 5.5 m (exactly 5.5 m is not halved).
- ETA intervals and overlap categories; no probabilities.
- Six states; hysteresis; HIGH_RISK and SYSTEM_FAULT escalate without delay.
- Video mode: one vehicle. Two-vehicle conflict: scenario simulation only.
- Scenario B values on slide 5 come from the running app.
- 20 m / 57 m on slide 1: calculated with 1.5 s, friction 0.45, level road.

## Proposals or assumptions
Hardware, roadmap, application sites, road friction, reaction time, sight distance and all safety impact. The comparison table describes generic basic devices, not surveyed products.

## Known gap
A vehicle the detector misses entirely (no track) can read NORMAL_MONITORING with valid calibration. Do not say missing data can never look normal.

## Readiness
Ready to rehearse. Before submitting: check the hackathon's template, slide and team-detail rules; open in Microsoft PowerPoint (rendering here used LibreOffice); time the talk (planned about 3 minutes).
