from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)

# MediaPipe Face Mesh landmark indices for each eye (6 points each)
LEFT_EYE_INDICES = [362, 385, 387, 263, 373, 380]
RIGHT_EYE_INDICES = [33, 160, 158, 133, 153, 144]

# Type alias for 6 2-D points
EyePoints = List[np.ndarray]


def _extract_eye_points(landmarks, indices: List[int], w: int, h: int) -> EyePoints:
    """Convert normalised landmark objects to pixel-space numpy arrays."""
    return [np.array([landmarks[i].x * w, landmarks[i].y * h]) for i in indices]


def compute_ear(eye_points: EyePoints) -> float:
    """
    Eye Aspect Ratio using the 6-point Dlib/MediaPipe formula:

        EAR = (||p2-p6|| + ||p3-p5||) / (2 * ||p1-p4||)

    Points are ordered [p1, p2, p3, p4, p5, p6] where p1/p4 are the
    horizontal corners and p2–p3/p5–p6 are the vertical pairs.
    """
    p1, p2, p3, p4, p5, p6 = eye_points
    vertical_1 = float(np.linalg.norm(p2 - p6))
    vertical_2 = float(np.linalg.norm(p3 - p5))
    horizontal = float(np.linalg.norm(p1 - p4))
    if horizontal < 1e-6:
        return 0.0
    return (vertical_1 + vertical_2) / (2.0 * horizontal)


class EyeDetector:
    """Extracts EAR values for both eyes from FaceData produced by FaceDetector."""

    def extract(self, face_data: Optional[Dict[str, Any]]) -> Optional[Tuple[float, float]]:
        """
        Compute (left_ear, right_ear) from face_data.

        Returns None if face_data is absent, flagged as multiple_faces, or
        landmarks cannot be found.
        """
        if face_data is None:
            return None
        if face_data.get("multiple_faces"):
            return None

        landmarks = face_data.get("landmarks")
        if landmarks is None:
            return None

        w = face_data.get("frame_width", 640)
        h = face_data.get("frame_height", 480)

        try:
            left_pts = _extract_eye_points(landmarks, LEFT_EYE_INDICES, w, h)
            right_pts = _extract_eye_points(landmarks, RIGHT_EYE_INDICES, w, h)

            left_ear = compute_ear(left_pts)
            right_ear = compute_ear(right_pts)
            return (left_ear, right_ear)
        except (IndexError, AttributeError, TypeError, ValueError) as exc:
            logger.debug("EAR extraction failed: %s", exc)
            return None
