# Local API

The default server is `http://127.0.0.1:8000`; the Vite development server proxies `/api` and `/ws` locally. JSON errors use a readable `detail` string. The API does not expose a raw video storage or upload endpoint.

## Monitoring

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/monitoring/start` | Create a session and reset live analysis. Optional body: `{"camera_id":"<MediaDeviceInfo.deviceId>"}`. |
| `POST` | `/api/monitoring/stop` | Stop monitoring and persist final summary fields. |
| `GET` | `/api/monitoring/current` | Return active state, session ID, and calibration status. |
| `WS` | `/ws/monitoring` | Receive local webcam frames and return live derived data. |

WebSocket client frames:

```json
{"type":"frame","camera_id":"browser-device-id","image":"base64-jpeg"}
```

Frames larger than the server's 5 MB encoded-image limit, malformed JSON/images, and frames sent before starting receive a readable error. A successful response is `{"type":"frame","data":{...}}`, containing posture, eye, distance, alerts, recommendations, calibration progress, detection flags, a user message where needed, and a base64 annotated preview JPEG. If more than one person is detected, analysis is suppressed. No raw image is stored. WebSocket disconnects do not end a session; explicitly stop the session through REST.

The posture object has a nullable `score`: it is `null` with state `UNKNOWN` until calibration and valid landmarks are available. Eye state and distance status use `UNKNOWN` when the required landmarks are missing. Approximate distance is returned in centimetres and is not a precision measurement.

## Session history and analytics

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/sessions` | List recent sessions. |
| `GET` | `/api/sessions/{id}` | Session summary and its alerts. |
| `GET` | `/api/analytics/today` | Completed-session summaries for today (UTC). |
| `GET` | `/api/analytics/weekly` | Completed-session summaries from the last 7 days. |
| `GET` | `/api/analytics/monthly` | Completed-session summaries from the last 30 days. |
| `GET` | `/api/alerts?limit=50` | Recent alert records. `limit` is 1–500. |
| `POST` | `/api/alerts/{id}/dismiss` | Mark an alert as acknowledged. |

Analytics return session counts, available aggregate metrics, and trend arrays; absent measurements remain `null` or empty. The frontend displays an honest empty state when there are no completed sessions.

## Preferences and calibration

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/api/settings` | Read the four supported preferences. |
| `PUT` | `/api/settings` | Update camera ID/type, posture warning duration, or distance warning boundary. |
| `POST` | `/api/calibration` | Begin a 30-valid-frame calibration. |
| `GET` | `/api/calibration` | Return saved status and live progress. |

Settings JSON fields:

```json
{
  "camera_id": "browser-device-id",
  "camera_type": "builtin",
  "posture_warning_duration_sec": 10,
  "distance_warning_cm": 55
}
```

`camera_type` is `builtin`, `external`, or `unconfirmed`. The browser does not reliably determine that type; the user must select it. Distance calibration is available for either selected camera type.

Calibration request body:

```json
{"kind":"posture","camera_id":"browser-device-id"}
```

or

```json
{"kind":"distance","camera_id":"browser-device-id","camera_type":"builtin","known_distance_cm":60}
```

Distance reference values must be measured from the camera lens to the face and be between 30 and 200 cm. A calibration request requires an active monitoring session and frames for the matching camera. Calibration progress is included in WebSocket frame responses. Posture calibration is shared; distance calibration is saved per camera ID.
