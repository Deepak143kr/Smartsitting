from __future__ import annotations

import math
from typing import Any, Optional


class DistanceEstimator:
    """Approximate pinhole estimate based on iris-center separation."""

    DEFAULT_HORIZONTAL_FOV_DEGREES = 72.0
    ASSUMED_INTERPUPILLARY_DISTANCE_CM = 6.3

    def __init__(self) -> None:
        self._focal_length_px: Optional[float] = None
        self._is_calibrated = False

    @classmethod
    def focal_length(cls, image_width: int, fov_degrees: float | None = None) -> float:
        fov = math.radians(fov_degrees or cls.DEFAULT_HORIZONTAL_FOV_DEGREES)
        if image_width <= 0 or not 0 < fov < math.pi:
            raise ValueError("Invalid image width or horizontal field of view")
        return image_width / (2.0 * math.tan(fov / 2.0))

    @staticmethod
    def _separation(face_data: Optional[dict[str, Any]]) -> Optional[float]:
        if not face_data or face_data.get("multiple_faces"):
            return None
        value = face_data.get("iris_distance_px")
        return float(value) if value is not None and value > 1.0 else None

    def calibrate(self, face_data: dict[str, Any], known_distance_cm: float) -> bool:
        separation = self._separation(face_data)
        if separation is None or not 30.0 <= known_distance_cm <= 200.0:
            return False
        ipd = face_data.get("assumed_ipd_cm", self.ASSUMED_INTERPUPILLARY_DISTANCE_CM)
        self._focal_length_px = separation * known_distance_cm / float(ipd)
        self._is_calibrated = math.isfinite(self._focal_length_px) and self._focal_length_px > 0
        return self._is_calibrated

    def set_calibration(self, focal_length_px: Optional[float]) -> None:
        valid = focal_length_px is not None and math.isfinite(float(focal_length_px)) and focal_length_px > 0
        self._focal_length_px = float(focal_length_px) if valid else None
        self._is_calibrated = bool(valid)

    def estimate(self, face_data: Optional[dict[str, Any]]) -> Optional[float]:
        separation = self._separation(face_data)
        if separation is None:
            return None
        focal = self._focal_length_px
        if focal is None:
            width = int(face_data.get("frame_width", 0))
            if not width:
                return None
            focal = self.focal_length(width)
        distance = focal * self.ASSUMED_INTERPUPILLARY_DISTANCE_CM / separation
        return round(distance, 1) if math.isfinite(distance) and distance > 0 else None

    @property
    def is_calibrated(self) -> bool:
        return self._is_calibrated

    @property
    def focal_length_px(self) -> Optional[float]:
        return self._focal_length_px
