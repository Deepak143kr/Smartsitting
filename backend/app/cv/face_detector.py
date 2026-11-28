from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

import mediapipe as mp
import numpy as np
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

FACE_MODEL = Path(__file__).resolve().parents[2] / "models" / "face_landmarker.task"


class FaceDetector:
    def __init__(self, model_path: str | Path | None = None) -> None:
        path = Path(model_path or os.getenv("SmartSitting_FACE_MODEL", str(FACE_MODEL)))
        if not path.is_file():
            raise FileNotFoundError(f"Face Landmarker model not found: {path}. Run scripts/download_models.py.")
        options = vision.FaceLandmarkerOptions(
            base_options=python.BaseOptions(model_asset_path=str(path)),
            running_mode=vision.RunningMode.IMAGE,
            num_faces=2,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5,
            min_tracking_confidence=0.5,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
        )
        self._detector = vision.FaceLandmarker.create_from_options(options)

    def detect(self, frame: np.ndarray) -> Optional[dict[str, Any]]:
        if frame is None:
            return None
        h, w = frame.shape[:2]
        image = mp.Image(
            image_format=mp.ImageFormat.SRGB,
            data=np.ascontiguousarray(frame[:, :, ::-1]),
        )
        result = self._detector.detect(image)
        faces = result.face_landmarks or []
        if len(faces) > 1:
            return {"multiple_faces": True}
        if not faces:
            return None
        landmarks = faces[0]
        if len(landmarks) < 478:
            return {"landmarks": landmarks, "frame_width": w, "frame_height": h}
        left_iris = np.mean([[landmarks[i].x * w, landmarks[i].y * h] for i in range(468, 473)], axis=0)
        right_iris = np.mean([[landmarks[i].x * w, landmarks[i].y * h] for i in range(473, 478)], axis=0)
        eye_indices = (362, 385, 387, 263, 373, 380, 33, 160, 158, 133, 153, 144)
        return {
            "multiple_faces": False,
            "landmarks": landmarks,
            "frame_width": w,
            "frame_height": h,
            "iris_distance_px": float(np.linalg.norm(right_iris - left_iris)),
            "left_iris_px": left_iris.tolist(),
            "right_iris_px": right_iris.tolist(),
            "eye_landmark_points_px": [
                [float(landmarks[index].x * w), float(landmarks[index].y * h)]
                for index in eye_indices
            ],
            "assumed_ipd_cm": 6.3,
        }

    def close(self) -> None:
        self._detector.close()
