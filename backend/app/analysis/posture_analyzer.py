from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, Optional

import numpy as np

LandmarkDict = Dict[str, Dict[str, float]]


class PostureStatus(str, Enum):
    GOOD = "GOOD"
    SLIGHTLY_POOR = "SLIGHTLY_POOR"
    FORWARD_HEAD = "FORWARD_HEAD"
    SHOULDER_TILT = "SHOULDER_TILT"
    SLOUCHING = "SLOUCHING"
    UNKNOWN = "UNKNOWN"


@dataclass
class PostureResult:
    status: PostureStatus
    score: Optional[int]
    shoulder_angle: Optional[float] = None
    head_tilt: Optional[float] = None
    forward_head_offset: Optional[float] = None
    slouch_indicator: Optional[float] = None
    lateral_head_offset: Optional[float] = None
    details: Dict[str, Any] | None = None


@dataclass
class PostureBaseline:
    shoulder_angle: float
    head_tilt: float
    forward_head_offset: float
    nose_y: float
    shoulder_mid_y: float
    head_shoulder_vertical: float = 0.0
    shoulder_width: float = 0.0
    lateral_head_offset: float = 0.0


REQUIRED_LANDMARKS = (
    "NOSE", "LEFT_EAR", "RIGHT_EAR", "LEFT_SHOULDER", "RIGHT_SHOULDER"
)


class PostureAnalyzer:
    """Transparent upper-body geometry comparison against the user's baseline."""

    CALIBRATION_VERSION = 2
    VISIBILITY_MIN = 0.5
    FORWARD_TOLERANCE = 0.06
    FORWARD_HEAD_STATUS_THRESHOLD = 0.08
    VERTICAL_TOLERANCE = 0.03
    LATERAL_TOLERANCE = 0.06
    ANGLE_TOLERANCE_DEG = 8.0
    FORWARD_SCORE_LIMIT = 0.25
    VERTICAL_SCORE_LIMIT = 0.25
    LATERAL_SCORE_LIMIT = 0.30
    ANGLE_SCORE_LIMIT_DEG = 45.0

    def __init__(self) -> None:
        self._baseline: Optional[PostureBaseline] = None

    @staticmethod
    def _point(landmarks: LandmarkDict, name: str) -> np.ndarray:
        item = landmarks[name]
        if item.get("visibility", 1.0) < PostureAnalyzer.VISIBILITY_MIN:
            raise ValueError(f"{name} visibility is too low")
        return np.array([float(item["x"]), float(item["y"])])

    @staticmethod
    def _line_angle_degrees(start: np.ndarray, end: np.ndarray) -> float:
        vector = end - start
        angle = math.degrees(math.atan2(vector[1], vector[0]))
        return (angle + 90.0) % 180.0 - 90.0

    @staticmethod
    def _mean_line_angle_degrees(angles: np.ndarray) -> float:
        radians = np.deg2rad(angles * 2.0)
        angle = math.degrees(math.atan2(float(np.sin(radians).mean()), float(np.cos(radians).mean()))) / 2.0
        return (angle + 90.0) % 180.0 - 90.0

    @staticmethod
    def _line_angle_difference(first: float, second: float) -> float:
        return abs((first - second + 90.0) % 180.0 - 90.0)

    @staticmethod
    def _normalized_severity(delta: float, tolerance: float, full_penalty_at: float) -> float:
        if delta <= tolerance:
            return 0.0
        return min(1.0, (delta - tolerance) / (full_penalty_at - tolerance))

    @classmethod
    def is_valid(cls, landmarks: Optional[LandmarkDict]) -> bool:
        if not landmarks or any(name not in landmarks for name in REQUIRED_LANDMARKS):
            return False
        try:
            points = [cls._point(landmarks, name) for name in REQUIRED_LANDMARKS]
            depths = [float(landmarks[name]["z"]) for name in REQUIRED_LANDMARKS]
            return all(np.isfinite(point).all() for point in points) and all(np.isfinite(depth) for depth in depths)
        except (KeyError, TypeError, ValueError):
            return False

    def geometry(self, landmarks: LandmarkDict) -> PostureBaseline:
        if not self.is_valid(landmarks):
            raise ValueError("Required upper-body landmarks are missing or low-confidence")
        nose = self._point(landmarks, "NOSE")
        left_ear = self._point(landmarks, "LEFT_EAR")
        right_ear = self._point(landmarks, "RIGHT_EAR")
        left_shoulder = self._point(landmarks, "LEFT_SHOULDER")
        right_shoulder = self._point(landmarks, "RIGHT_SHOULDER")
        shoulder_width = float(np.linalg.norm(right_shoulder - left_shoulder))
        if shoulder_width < 1e-4:
            raise ValueError("Shoulder landmarks are too close to measure")
        head_center = (left_ear + right_ear) / 2.0
        shoulder_mid = (left_shoulder + right_shoulder) / 2.0
        shoulder_angle = self._line_angle_degrees(left_shoulder, right_shoulder)
        head_tilt = self._line_angle_degrees(left_ear, right_ear)
        nose_z = float(landmarks["NOSE"]["z"])
        shoulder_mid_z = (float(landmarks["LEFT_SHOULDER"]["z"]) + float(landmarks["RIGHT_SHOULDER"]["z"])) / 2.0
        # MediaPipe's normalized z decreases as landmarks move closer to the camera.
        forward = float((shoulder_mid_z - nose_z) / shoulder_width)
        vertical = float((shoulder_mid[1] - head_center[1]) / shoulder_width)
        lateral = float((nose[0] - shoulder_mid[0]) / shoulder_width)
        return PostureBaseline(
            shoulder_angle=shoulder_angle,
            head_tilt=head_tilt,
            forward_head_offset=forward,
            nose_y=float(nose[1]),
            shoulder_mid_y=float(shoulder_mid[1]),
            head_shoulder_vertical=vertical,
            shoulder_width=shoulder_width,
            lateral_head_offset=lateral,
        )

    def calculate_shoulder_angle(self, landmarks: LandmarkDict) -> float:
        left = self._point(landmarks, "LEFT_SHOULDER")
        right = self._point(landmarks, "RIGHT_SHOULDER")
        return self._line_angle_degrees(left, right)

    def calculate_head_tilt(self, landmarks: LandmarkDict) -> float:
        left = self._point(landmarks, "LEFT_EAR")
        right = self._point(landmarks, "RIGHT_EAR")
        return self._line_angle_degrees(left, right)

    def calculate_forward_head_offset(self, landmarks: LandmarkDict) -> float:
        nose = self._point(landmarks, "NOSE")
        left = self._point(landmarks, "LEFT_SHOULDER")
        right = self._point(landmarks, "RIGHT_SHOULDER")
        width = float(np.linalg.norm(right - left))
        if width < 1e-4:
            raise ValueError("Shoulder landmarks are too close to measure")
        shoulder_depth = (float(landmarks["LEFT_SHOULDER"]["z"]) + float(landmarks["RIGHT_SHOULDER"]["z"])) / 2.0
        return float((shoulder_depth - float(landmarks["NOSE"]["z"])) / width)

    def calculate_slouch_indicator(
        self, landmarks: LandmarkDict, baseline: Optional[PostureBaseline] = None
    ) -> float:
        reference = baseline or self._baseline
        if reference is None:
            raise ValueError("Posture has not been calibrated")
        current = self.geometry(landmarks)
        return float(reference.head_shoulder_vertical - current.head_shoulder_vertical)

    def calibrate(self, landmarks: LandmarkDict) -> bool:
        try:
            self._baseline = self.geometry(landmarks)
            return True
        except (KeyError, TypeError, ValueError):
            return False

    def calibrate_from_samples(self, samples: list[LandmarkDict]) -> bool:
        geometries = []
        for sample in samples:
            try:
                geometries.append(self.geometry(sample))
            except (KeyError, TypeError, ValueError):
                continue
        if not geometries:
            return False
        values = np.array([
            [g.shoulder_angle, g.head_tilt, g.forward_head_offset, g.nose_y,
             g.shoulder_mid_y, g.head_shoulder_vertical, g.shoulder_width,
             g.lateral_head_offset]
            for g in geometries
        ], dtype=float)
        mean = values.mean(axis=0)
        mean[0] = self._mean_line_angle_degrees(values[:, 0])
        mean[1] = self._mean_line_angle_degrees(values[:, 1])
        self._baseline = PostureBaseline(*map(float, mean))
        return True

    def set_baseline(self, baseline: Optional[dict[str, float]]) -> None:
        if baseline is None:
            self._baseline = None
            return
        expected = set(PostureBaseline.__dataclass_fields__)
        if set(baseline) != expected or not all(np.isfinite(float(value)) for value in baseline.values()):
            raise ValueError("Invalid posture calibration values")
        self._baseline = PostureBaseline(**{key: float(value) for key, value in baseline.items()})

    @property
    def has_baseline(self) -> bool:
        return self._baseline is not None

    @property
    def baseline(self) -> Optional[PostureBaseline]:
        return self._baseline

    def classify_posture(self, landmarks: Optional[LandmarkDict]) -> PostureResult:
        if not self.has_baseline or not self.is_valid(landmarks):
            return PostureResult(PostureStatus.UNKNOWN, None)
        try:
            current = self.geometry(landmarks)
        except (KeyError, TypeError, ValueError):
            return PostureResult(PostureStatus.UNKNOWN, None)
        base = self._baseline
        assert base is not None
        forward_delta = abs(current.forward_head_offset - base.forward_head_offset)
        vertical_delta = abs(current.head_shoulder_vertical - base.head_shoulder_vertical)
        lateral_delta = abs(current.lateral_head_offset - base.lateral_head_offset)
        shoulder_delta = self._line_angle_difference(current.shoulder_angle, base.shoulder_angle)
        head_tilt_delta = self._line_angle_difference(current.head_tilt, base.head_tilt)
        slouch_delta = base.head_shoulder_vertical - current.head_shoulder_vertical
        severities = {
            "forward": self._normalized_severity(
                forward_delta, self.FORWARD_TOLERANCE, self.FORWARD_SCORE_LIMIT
            ),
            "vertical": self._normalized_severity(
                vertical_delta, self.VERTICAL_TOLERANCE, self.VERTICAL_SCORE_LIMIT
            ),
            "lateral": self._normalized_severity(
                lateral_delta, self.LATERAL_TOLERANCE, self.LATERAL_SCORE_LIMIT
            ),
            "shoulder_angle": self._normalized_severity(
                shoulder_delta, self.ANGLE_TOLERANCE_DEG, self.ANGLE_SCORE_LIMIT_DEG
            ),
            "head_tilt": self._normalized_severity(
                head_tilt_delta, self.ANGLE_TOLERANCE_DEG, self.ANGLE_SCORE_LIMIT_DEG
            ),
        }
        penalty = (
            40 * severities["forward"]
            + 30 * severities["vertical"]
            + 12 * severities["lateral"] ** 2
            + 10 * severities["shoulder_angle"] ** 2
            + 8 * severities["head_tilt"] ** 2
        )
        score = max(0, round(100 - penalty))

        if forward_delta > self.FORWARD_HEAD_STATUS_THRESHOLD:
            status = PostureStatus.FORWARD_HEAD
        elif shoulder_delta > self.ANGLE_TOLERANCE_DEG * 1.5 or head_tilt_delta > self.ANGLE_TOLERANCE_DEG * 1.5:
            status = PostureStatus.SHOULDER_TILT
        elif slouch_delta > self.VERTICAL_TOLERANCE * 2:
            status = PostureStatus.SLOUCHING
        elif score < 100:
            status = PostureStatus.SLIGHTLY_POOR
        else:
            status = PostureStatus.GOOD

        return PostureResult(
            status=status,
            score=score,
            shoulder_angle=round(current.shoulder_angle, 2),
            head_tilt=round(current.head_tilt, 2),
            forward_head_offset=round(current.forward_head_offset, 4),
            slouch_indicator=round(slouch_delta, 4),
            lateral_head_offset=round(current.lateral_head_offset, 4),
            details={
                "forward_deviation": round(forward_delta, 4),
                "vertical_deviation": round(vertical_delta, 4),
                "lateral_deviation": round(lateral_delta, 4),
                "shoulder_angle_deviation": round(shoulder_delta, 2),
                "head_tilt_deviation": round(head_tilt_delta, 2),
                "score_severity": {key: round(value, 4) for key, value in severities.items()},
                "tolerance": {
                    "forward": self.FORWARD_TOLERANCE,
                    "vertical": self.VERTICAL_TOLERANCE,
                    "lateral": self.LATERAL_TOLERANCE,
                    "angle_degrees": self.ANGLE_TOLERANCE_DEG,
                },
                "full_penalty_at": {
                    "forward": self.FORWARD_SCORE_LIMIT,
                    "vertical": self.VERTICAL_SCORE_LIMIT,
                    "lateral": self.LATERAL_SCORE_LIMIT,
                    "angle_degrees": self.ANGLE_SCORE_LIMIT_DEG,
                },
            },
        )
