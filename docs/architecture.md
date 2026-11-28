# Architecture

SmartSitting runs as a local React client and a loopback-only FastAPI process. The browser owns the webcam stream and sends JPEG frames to the local backend. The backend runs the official MediaPipe Tasks detectors and returns derived values and an annotated preview. Only session-level summaries and interval-sampled derived metrics are written to SQLite.

```mermaid
flowchart LR
  Cam[Browser webcam] -->|local JPEG frames| WS[FastAPI WebSocket]
  WS --> CV[MediaPipe Pose and Face Tasks]
  CV --> Geom[Geometry and EAR]
  Geom --> Rules[Posture, eye, distance and temporal rules]
  Rules --> Alert[Central alert cooldown]
  Rules -->|derived frame and preview| React[React Monitor]
  Rules -->|30-second aggregate samples| DB[(SQLAlchemy / SQLite)]
  React -->|REST settings and sessions| API[FastAPI REST]
  API <--> DB
  React --> Analytics[Recharts Analytics]
```

## Modules

- `backend/app/cv/pose_detector.py`: MediaPipe Pose Landmarker; only nose, ears and shoulders are returned to posture analysis.
- `backend/app/cv/face_detector.py`: MediaPipe Face Landmarker, supports detection of more than one visible face and returns iris centers.
- `backend/app/cv/eye_detector.py`: six-point eye landmark extraction and EAR.
- `backend/app/cv/distance_estimator.py`: default FOV pinhole estimate and per-camera focal scale derived from a known-distance calibration.
- `backend/app/analysis/`: geometry, score, blink state machine, distance states, recommendations and sustained-condition timers.
- `backend/app/services/monitoring_service.py`: one-session orchestration, calibration collection, aggregation, preview annotation, and per-frame output.
- `backend/app/services/alert_engine.py`: single category cooldown gate for posture, eye, distance, and break alerts.
- `backend/app/api/routes.py`: the documented REST resources and `/ws/monitoring`.
- `backend/app/database/`: SQLAlchemy models and asynchronous SQLite engine. Metrics are sampled at a 30-second interval; there is no per-frame table insert.
- `frontend/src/hooks/useMonitoring.js`: obtains browser permission, stops camera tracks on stop, and sends frames at 5 frames per second.

## Runtime and privacy boundary

The default server address is `127.0.0.1`. The supported setup is a browser and backend running on the same machine. The browser sends video only to the local WebSocket and stops its media tracks when monitoring stops or the application closes. The service does not upload data to a remote endpoint or save unannotated frames. The in-memory annotated preview is sent back to the browser.

Posture calibration is global to the local user's installation. Distance calibration is keyed to the browser's selected `MediaDeviceInfo.deviceId`; switching to another camera selects a different calibration (or the default approximation). Browser device identifiers may change when site data or privacy settings change.

## Database records

The database contains simple monitoring preferences, posture and distance calibration payloads, completed/current session summaries, alert records, and interval-sampled posture/eye/distance metrics. No image, video, audio, or face embedding is stored. Analytics use completed sessions and return empty values when no history exists.
