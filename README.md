# SmartSitting

**Computer Vision-Based Sitting Posture, Eye Fatigue and Screen Distance Monitoring System**

SmartSitting is a local, single-user webcam application. It derives upper-body posture geometry, eye-blink behaviour, and an approximate camera-to-face distance using MediaPipe Tasks landmarks and transparent rules. It does not train a classifier, use a training dataset, diagnose a condition, or store raw video.

## Requirements

- Python 3.11 or newer (use a Python version supported by the installed MediaPipe wheel)
- Node.js 20 or newer and npm
- A webcam and a browser that supports `getUserMedia` (localhost is a secure context)
- Internet access once to download the official MediaPipe task model files

## Install and run

From the project directory, open two terminals.

### Backend

Virtual environments are tied to the Python installation and paths on the machine where they were created. If you copied this project from another computer, recreate `backend/.venv` using the steps below instead of reusing the copied environment.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts\download_models.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

The model files are stored in `backend/models/` and are not fetched at runtime. The SQLite database is created as `backend/SmartSitting.db` when the backend starts.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Open the localhost URL printed by Vite (normally `http://localhost:5173`). Keep the API bound to loopback; when running locally, webcam frames are sent to the local backend over its WebSocket and are not uploaded to a cloud service. Browser camera permission is required.

## Deploy a private website on Render

The root `Dockerfile` builds the React site and serves it from FastAPI, keeping the site, REST API, and camera WebSocket on one HTTPS origin. The deployment requires a shared site password and refuses to start without `APP_PASSWORD`.

1. Push the project to GitHub, then in Render choose **New → Web Service** and connect the `Smartsitting` repository. Leave the root directory as `.`, select Docker, and choose a plan with enough memory for MediaPipe (2 GB or more is recommended).
2. Add a persistent disk mounted at `/var/data`. SQLite session history is lost when the service is replaced unless the database is on persistent storage.
3. Add these environment variables in Render:

   | Key | Value |
   | --- | --- |
   | `APP_PASSWORD` | At least 20 characters; generate one with `python -c "import secrets; print(secrets.token_urlsafe(32))"` |
   | `DATABASE_URL` | `sqlite+aiosqlite:////var/data/SmartSitting.db` |

   `AUTH_COOKIE_SECURE` is enabled in the Docker image. Keep the password in Render's environment settings; do not commit it to GitHub.
4. Set the health check path to `/health`, deploy, and open the `onrender.com` URL. Sign in with the password, allow camera permission, and complete calibration.

The password protects the API and camera WebSocket as well as the UI. It is a single shared account, not multi-user authentication; only give it to trusted users. Monitoring sends camera frames over HTTPS to the Render backend for live analysis. The app does not save raw frames, but it does save derived metrics and session summaries on the persistent disk. Use the in-app notice to inform anyone whose camera is monitored.

## First use

1. In **Settings**, choose the camera and explicitly select **Built-in camera** or **External webcam**. The browser does not reliably tell the app which kind it is.
2. Set the posture warning duration and distance warning boundary if desired; defaults are 10 seconds and 55 cm.
3. Select **Calibrate posture**, sit comfortably upright, and hold the position while 30 valid frames are collected. Before this succeeds, posture score/state remains `UNKNOWN`.
4. Enter a measured distance from the selected webcam lens to your face and select **Calibrate distance**. This works with built-in and external cameras; hold position for 30 valid frames. Recalibrate when changing cameras. The calibration is saved per browser camera identifier.
5. Start monitoring. Stop monitoring to save final session statistics. Camera tracks are stopped immediately on stop.

The distance measurement is always labeled **approximate**. The default assumes a 60-degree horizontal field of view and 6.3 cm interpupillary distance; these are engineering assumptions, not camera specifications or personal measurements.

## Project map

```text
backend/app/analysis/       Posture, eye, distance, temporal rules and recommendations
backend/app/cv/             MediaPipe Tasks wrappers and distance geometry
backend/app/api/            REST routes and frame WebSocket
backend/app/database/       SQLAlchemy models, SQLite engine and repositories
backend/app/services/       Monitoring orchestration and central alert cooldown
backend/app/schemas/        Pydantic response/input schemas
backend/tests/              Geometry, temporal, API and MediaPipe integration tests
frontend/src/pages/         Monitor, Analytics and Settings
frontend/src/hooks/         Local webcam and session lifecycle
docs/                       Architecture, methodology, and endpoint reference
```

## Testing

With the backend virtual environment active and both task models downloaded:

```powershell
cd backend
pytest -q
```

The integration test sends a real decoded image through the official Pose and Face Landmarker tasks, the frame-processing WebSocket, and SQLite. A blank frame is used in the automated test to verify safe `UNKNOWN` handling when no person is present; it is not treated as a detected person or as a monitoring result. To test real posture/face landmark behavior, run the app with a consenting user and a webcam.

Build the frontend:

```powershell
cd frontend
npm run build
```

## Privacy and limitations

- Camera processing is local when the app is run on the same machine using the documented loopback configuration. Raw webcam frames are not written to disk; only derived metrics, settings, calibrations, alerts, and session summaries are persisted.
- Posture analysis uses nose, ears, and shoulders only. It is **Upper-Body Slouch Detection** and does not measure the complete spine.
- Low light, occlusion, camera angle, and landmark tracking affect results. Multiple visible people are not monitored.
- Distance is an approximation sensitive to camera FOV, distortion, cropping, image resolution, gaze/iris movement, and the assumed interpupillary distance.
- Eye fatigue risk is a behavioural indicator, not a medical diagnosis. Eye landmarks are not used to infer gaze direction.
- Project alert and scoring boundaries are engineering defaults, not validated medical or ergonomic thresholds. SmartSitting does not claim measured accuracy.

See [docs/architecture.md](docs/architecture.md), [docs/methodology.md](docs/methodology.md), and [docs/api.md](docs/api.md).
