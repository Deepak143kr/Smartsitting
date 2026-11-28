from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import mediapipe as mp
import numpy as np
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

POSE_MODEL = Path(__file__).resolve().parents[2] / "models" / "pose_landmarker_lite.task"
POSE_IDS = {"NOSE": 0, "LEFT_EAR": 7, "RIGHT_EAR": 8, "LEFT_SHOULDER": 11, "RIGHT_SHOULDER": 12}


class PoseDetector:
    def __init__(self, model_path: str | Path | None = None) -> None:
        path = Path(model_path or os.getenv("SmartSitting_POSE_MODEL", str(POSE_MODEL)))
        if not path.is_file():
            raise FileNotFoundError(f"Pose Landmarker model not found: {path}. Run scripts/download_models.py.")
        options = vision.PoseLandmarkerOptions(
            base_options=python.BaseOptions(model_asset_path=str(path)),
            running_mode=vision.RunningMode.IMAGE,
            num_poses=2,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
            output_segmentation_masks=False,
        )
        self._detector = vision.PoseLandmarker.create_from_options(options)

    def detect(self, frame: np.ndarray) -> Optional[dict]:
        if frame is None:
            return None
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2_rgb(frame))
        result = self._detector.detect(image)
        poses = result.pose_landmarks or []
        if len(poses) > 1:
            return {"multiple_people": True}
        if not poses:
            return None
        landmarks = poses[0]
        output = {}
        for name, index in POSE_IDS.items():
            point = landmarks[index]
            output[name] = {
                "x": float(point.x), "y": float(point.y), "z": float(point.z),
                "visibility": float(point.visibility or 0.0),
            }
        return output

    def close(self) -> None:
        self._detector.close()


def cv2_rgb(frame: np.ndarray) -> np.ndarray:
    return np.ascontiguousarray(frame[:, :, ::-1])
