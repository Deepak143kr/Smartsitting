from __future__ import annotations

import urllib.request
from pathlib import Path

MODEL_DIR = Path(__file__).resolve().parents[1] / "models"
MODELS = {
    "pose_landmarker_lite.task": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task",
    "face_landmarker.task": "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
}


def main() -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for filename, url in MODELS.items():
        target = MODEL_DIR / filename
        if target.is_file() and target.stat().st_size > 1_000_000:
            print(f"Already present: {target}")
            continue
        print(f"Downloading official MediaPipe model: {filename}")
        temporary = target.with_suffix(target.suffix + ".download")
        try:
            urllib.request.urlretrieve(url, temporary)
            if temporary.stat().st_size <= 1_000_000:
                raise RuntimeError(f"Downloaded model appears incomplete: {filename}")
            temporary.replace(target)
        finally:
            if temporary.exists():
                temporary.unlink()
        print(f"Saved: {target}")


if __name__ == "__main__":
    main()
