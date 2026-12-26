# Hardware Integration Roadmap (Planning Only)

> **Status:** Proposed only; not built or field-tested in this submission.

## Proposed Architecture

```text
[Roadside Node A]                         [Roadside Node B]
  Sensor (Radar/Camera)                     Sensor (Radar/Camera)
  ESP32-S3 MCU                              ESP32-S3 MCU
        |                                         |
        +---- HazardMessage (ESP-NOW / LoRa) -----+
                            |
                  [Local Risk Consumer]
                  -> Advisory LED Sign / Buzzer
```

## Candidate Components & Illustrative BOM Ranges (Per Node)

| Component | Candidate | Illustrative Cost Range (INR) |
|---|---|---|
| Microcontroller + Radio | ESP32-S3 / ESP32-WROOM | ₹450 – ₹900 |
| Primary Motion Sensor | 24 GHz Doppler/FMCW Radar module (preferred over camera-only for speed) | ₹1,200 – ₹3,500 |
| Optional Vision Sensor | Low-power camera module (for classification/verification) | ₹600 – ₹1,800 |
| Warning Output | High-brightness amber LED matrix + driver | ₹1,500 – ₹3,500 |
| Power | 12V LiFePO4 battery + 10W–20W solar panel + MPPT | ₹2,500 – ₹5,000 |
| Enclosure | IP65 weatherproof polycarbonate housing + pole mount | ₹800 – ₹1,800 |

*Note: Cost ranges are illustrative estimates, not vendor quotations.*

## Sensor & Communication Tradeoffs

- **Radar vs. Camera:** Radar provides direct radial speed in fog/night without perspective calibration, whereas cameras provide object classification. Future hardware should pair or validate radar speed before field trials.
- **ESP-NOW vs. LoRa/Sub-GHz:** ESP-NOW offers low latency (< 20 ms) for short line-of-sight (< 200 m), while LoRa/Sub-GHz handles non-line-of-sight blind curves better at lower bandwidth.
- **Fail-Safe Hardware Rule:** Local nodes must default to an explicit fault/caution state on heartbeat loss, matching `MessageFreshnessValidator` and `HazardMessage`.
