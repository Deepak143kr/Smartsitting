from __future__ import annotations

import base64
import logging
import math
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime
from statistics import mean, median
from typing import Any, Optional

import cv2
import numpy as np

from app.analysis.distance_analyzer import DistanceAnalyzer, DistanceStatus
from app.analysis.eye_analyzer import EyeAnalyzer, EyeFatigueRisk
from app.analysis.posture_analyzer import PostureAnalyzer, PostureStatus
from app.analysis.recommendations import get_recommendations
from app.analysis.temporal_analyzer import TemporalAnalyzer
from app.config import settings
from app.cv.distance_estimator import DistanceEstimator
from app.cv.eye_detector import EyeDetector
from app.cv.face_detector import FaceDetector
from app.cv.pose_detector import PoseDetector
from app.schemas.monitoring import AlertData, DistanceData, EyeData, MonitoringFrame, PostureData
from app.services.alert_engine import AlertEngine

logger = logging.getLogger(__name__)


@dataclass
class CalibrationRun:
    kind: str
    camera_id: str
    required: int = 30
    known_distance_cm: Optional[float] = None
    samples: list[Any] = field(default_factory=list)


@dataclass
class SessionStats:
    posture_scores: list[int] = field(default_factory=list)
    blink_count: int = 0
    blink_rate: float = 0.0
    blink_rates: list[float] = field(default_factory=list)
    eye_fatigue_risk: str = "UNKNOWN"
    prolonged_closures: int = 0
    distance_readings: list[float] = field(default_factory=list)
    poor_posture_seconds: float = 0.0
    too_close_seconds: float = 0.0
    alert_counts: dict[str, int] = field(default_factory=dict)
    frame_count: int = 0
    last_frame_at: Optional[float] = None


class MonitoringService:
    """Local frame processing and temporal state for one active monitor session."""

    _instance: Optional["MonitoringService"] = None
    POSTURE_SCORE_SMOOTHING_SECONDS = 1.0

    @classmethod
    def get_instance(cls) -> "MonitoringService":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self) -> None:
        self._pose_detector: Optional[PoseDetector] = None
        self._face_detector: Optional[FaceDetector] = None
        self._eye_detector = EyeDetector()
        self._distance_estimator = DistanceEstimator()
        self._distance_calibrations: dict[str, float] = {}
        self._posture_analyzer = PostureAnalyzer()
        self._eye_analyzer = EyeAnalyzer()
        self._distance_analyzer = DistanceAnalyzer()
        self._posture_temporal = TemporalAnalyzer(settings.POSTURE_WARNING_DURATION_SEC, settings.POSTURE_ALERT_COOLDOWN_SEC, "posture")
        self._distance_temporal = TemporalAnalyzer(10, settings.ALERT_COOLDOWN_SEC, "distance")
        self._eye_temporal = TemporalAnalyzer(30, settings.ALERT_COOLDOWN_SEC, "eye")
        self._alert_engine = AlertEngine(settings.ALERT_COOLDOWN_SEC)
        self.is_running = False
        self.current_session_id: Optional[int] = None
        self._session_started_at: Optional[float] = None
        self._stats = SessionStats()
        self._camera_id = "default"
        self._camera_type = "unconfirmed"
        self._calibration_run: Optional[CalibrationRun] = None
        self._completed_calibration: Optional[dict[str, Any]] = None
        self._break_alerted = False
        self._smoothed_posture_score: Optional[float] = None
        self._last_posture_score_at: Optional[float] = None

    def _ensure_detectors(self) -> None:
        if self._pose_detector is None:
            self._pose_detector = PoseDetector()
        if self._face_detector is None:
            self._face_detector = FaceDetector()

    def start_monitoring(self, session_id: int) -> None:
        if self.is_running:
            raise RuntimeError("Monitoring is already active")
        self.current_session_id = session_id
        self._session_started_at = time.time()
        self._stats = SessionStats()
        self._eye_analyzer.reset()
        self._distance_analyzer.reset()
        self._posture_temporal.reset()
        self._distance_temporal.reset()
        self._eye_temporal.reset()
        self._alert_engine.reset()
        self._break_alerted = False
        self._completed_calibration = None
        self._smoothed_posture_score = 100.0 if self._posture_analyzer.has_baseline else None
        self._last_posture_score_at = self._session_started_at if self._smoothed_posture_score is not None else None
        self.is_running = True

    def stop_monitoring(self) -> dict[str, Any]:
        if not self.is_running:
            return {}
        duration = self._elapsed()
        stats = self._stats
        output = {
            "session_id": self.current_session_id,
            "duration_seconds": round(duration, 1),
            "average_posture_score": round(mean(stats.posture_scores), 1) if stats.posture_scores else None,
            "poor_posture_duration_seconds": round(stats.poor_posture_seconds, 1),
            "blink_count": stats.blink_count,
            "average_blink_rate": round(mean(stats.blink_rates), 1) if stats.blink_rates else 0.0,
            "eye_fatigue_risk": stats.eye_fatigue_risk,
            "prolonged_closure_count": stats.prolonged_closures,
            "average_distance_cm": round(mean(stats.distance_readings), 1) if stats.distance_readings else None,
            "minimum_distance_cm": round(min(stats.distance_readings), 1) if stats.distance_readings else None,
            "maximum_distance_cm": round(max(stats.distance_readings), 1) if stats.distance_readings else None,
            "too_close_duration_seconds": round(stats.too_close_seconds, 1),
            "posture_warning_count": stats.alert_counts.get("POSTURE", 0),
            "eye_warning_count": stats.alert_counts.get("EYE", 0),
            "distance_warning_count": stats.alert_counts.get("DISTANCE", 0),
            "alert_count": sum(stats.alert_counts.values()),
            "break_count": stats.alert_counts.get("BREAK", 0),
        }
        self.is_running = False
        self.current_session_id = None
        self._session_started_at = None
        self._calibration_run = None
        return output

    def _elapsed(self) -> float:
        return max(0.0, time.time() - self._session_started_at) if self._session_started_at else 0.0

    def _smooth_posture_score(self, score: Optional[int], timestamp: float) -> Optional[int]:
        if score is None:
            self._smoothed_posture_score = None
            self._last_posture_score_at = None
            return None
        if self._smoothed_posture_score is None or self._last_posture_score_at is None:
            self._smoothed_posture_score = float(score)
        else:
            elapsed = max(0.0, timestamp - self._last_posture_score_at)
            alpha = 1.0 - math.exp(-elapsed / self.POSTURE_SCORE_SMOOTHING_SECONDS)
            self._smoothed_posture_score += alpha * (score - self._smoothed_posture_score)
        self._last_posture_score_at = timestamp
        return max(0, min(100, round(self._smoothed_posture_score)))

    def begin_calibration(self, kind: str, camera_id: str, known_distance_cm: Optional[float] = None) -> None:
        if kind not in {"posture", "distance"}:
            raise ValueError("Calibration kind must be posture or distance")
        if kind == "distance" and (known_distance_cm is None or not 30 <= known_distance_cm <= 200):
            raise ValueError("Distance calibration must be between 30 and 200 cm")
        self._calibration_run = CalibrationRun(kind, camera_id, known_distance_cm=known_distance_cm)
        self._completed_calibration = None

    def cancel_calibration(self) -> None:
        self._calibration_run = None

    def calibration_progress(self) -> dict[str, Any]:
        run = self._calibration_run
        if run:
            return {"active": True, "kind": run.kind, "camera_id": run.camera_id,
                    "collected": len(run.samples), "required": run.required}
        return {"active": False, "kind": None, "collected": 0, "required": 30}

    @property
    def completed_calibration(self) -> Optional[dict[str, Any]]:
        return self._completed_calibration

    def clear_completed_calibration(self) -> None:
        self._completed_calibration = None

    def set_posture_calibration(self, payload: Optional[dict[str, Any]]) -> None:
        if payload is None:
            self._posture_analyzer.set_baseline(None)
            return
        if payload.get("calibration_version") != PostureAnalyzer.CALIBRATION_VERSION:
            self._posture_analyzer.set_baseline(None)
            logger.warning("Ignoring outdated posture calibration; recalibrate posture in Settings.")
            return
        baseline = {key: value for key, value in payload.items() if key != "calibration_version"}
        self._posture_analyzer.set_baseline(baseline)

    def set_distance_calibration(self, camera_id: str, focal_length_px: Optional[float]) -> None:
        if focal_length_px is not None and math.isfinite(float(focal_length_px)) and focal_length_px > 0:
            self._distance_calibrations[camera_id] = float(focal_length_px)
        else:
            self._distance_calibrations.pop(camera_id, None)
        if self._camera_id == camera_id:
            self._distance_estimator.set_calibration(focal_length_px)

    def update_preferences(self, preferences: dict[str, Any]) -> None:
        self._posture_temporal.warning_duration_sec = float(preferences["posture_warning_duration_sec"])
        self._distance_analyzer.warning_cm = float(preferences["distance_warning_cm"])
        self._camera_id = str(preferences["camera_id"])
        self._camera_type = str(preferences["camera_type"])
        self._distance_estimator.set_calibration(self._distance_calibrations.get(self._camera_id))

    def _select_camera(self, camera_id: str) -> None:
        if camera_id != self._camera_id:
            self._camera_id = camera_id
            self._distance_estimator.set_calibration(self._distance_calibrations.get(camera_id))

    def _collect_calibration(self, pose, face_data, camera_id: str) -> None:
        run = self._calibration_run
        if run is None or camera_id != run.camera_id:
            return
        if run.kind == "posture":
            if not self._posture_analyzer.is_valid(pose):
                return
            run.samples.append(pose)
            if len(run.samples) == run.required:
                if self._posture_analyzer.calibrate_from_samples(run.samples):
                    self._completed_calibration = {
                        "kind": "posture",
                        "camera_id": "global",
                        "payload": {
                            **asdict(self._posture_analyzer.baseline),
                            "calibration_version": PostureAnalyzer.CALIBRATION_VERSION,
                        },
                    }
                    self._calibration_run = None
        elif face_data and not face_data.get("multiple_faces") and face_data.get("iris_distance_px", 0) > 1:
            run.samples.append(float(face_data["iris_distance_px"]))
            if len(run.samples) == run.required:
                focal = median(run.samples) * float(run.known_distance_cm) / DistanceEstimator.ASSUMED_INTERPUPILLARY_DISTANCE_CM
                self.set_distance_calibration(run.camera_id, focal)
                self._completed_calibration = {
                    "kind": "distance", "camera_id": run.camera_id,
                    "payload": {"focal_length_px": focal, "known_distance_cm": run.known_distance_cm},
                }
                self._calibration_run = None

    def process_frame(self, frame: np.ndarray, camera_id: str = "default") -> MonitoringFrame:
        if not self.is_running or self.current_session_id is None:
            raise RuntimeError("Monitoring has not been started")
        if frame is None or frame.ndim != 3 or frame.shape[2] != 3:
            raise ValueError("Invalid image frame")
        self._ensure_detectors()
        self._select_camera(camera_id)
        now = time.time()
        elapsed = self._elapsed()
        pose = self._pose_detector.detect(frame) if self._pose_detector else None
        face = self._face_detector.detect(frame) if self._face_detector else None
        multiple = bool((pose and pose.get("multiple_people")) or (face and face.get("multiple_faces")))
        if multiple:
            pose, face = None, None
        self._collect_calibration(pose, face, camera_id)
        posture = self._posture_analyzer.classify_posture(pose)
        posture.score = self._smooth_posture_score(posture.score, now)
        ear_pair = self._eye_detector.extract(face) if face else None
        eye = self._eye_analyzer.update(ear_pair, timestamp=now, session_seconds=elapsed)
        distance_measurement = None
        if face and self._camera_type != "unconfirmed":
            needs_external_calibration = (
                self._camera_type == "external" and camera_id not in self._distance_calibrations
            )
            if not needs_external_calibration:
                distance_measurement = self._distance_estimator.estimate(face)
        distance = self._distance_analyzer.update(distance_measurement, timestamp=now)
        self._update_session_stats(posture, eye, distance, now)
        alerts = self._generate_alerts(posture.status, eye.eye_fatigue_risk, distance.status, now, elapsed)
        recommendations = get_recommendations(posture.status, eye.eye_fatigue_risk, distance.status, elapsed)
        message = None
        if multiple:
            message = "Multiple people detected. Please ensure only one person is visible."
        elif float(np.mean(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))) < 35:
            message = "Lighting is low. Add light so face and shoulder landmarks can be detected."
        elif pose is None and face is None:
            message = "No person detected. Sit within the camera view."
        preview = self._annotate(frame, pose, face)
        image_b64 = base64.b64encode(preview).decode("ascii") if preview else None
        return MonitoringFrame(
            timestamp=datetime.utcnow(),
            session_id=self.current_session_id,
            is_monitoring=True,
            posture=PostureData(
                status=posture.status, score=posture.score,
                shoulder_angle=posture.shoulder_angle, head_tilt=posture.head_tilt,
                forward_head_offset=posture.forward_head_offset,
                slouch_indicator=posture.slouch_indicator,
                lateral_head_offset=posture.lateral_head_offset,
            ),
            eye=EyeData(
                left_ear=eye.left_ear, right_ear=eye.right_ear, avg_ear=eye.avg_ear,
                blink_count=eye.blink_count, blink_rate=eye.blink_rate,
                avg_blink_interval=eye.avg_blink_interval,
                eye_fatigue_risk=eye.eye_fatigue_risk, eye_state=eye.eye_state,
                closure_duration_sec=eye.closure_duration_sec,
                eyes_open_duration_sec=eye.eyes_open_duration_sec,
                prolonged_closure_count=eye.prolonged_closure_count,
                is_prolonged_closure=eye.is_prolonged_closure,
            ),
            distance=DistanceData(
                distance_cm=distance.distance_cm, status=distance.status,
                too_close_duration_sec=distance.too_close_duration_sec,
                average_cm=distance.session_avg_cm, minimum_cm=distance.session_min_cm,
                maximum_cm=distance.session_max_cm,
            ),
            recommendations=recommendations,
            alerts=alerts,
            face_detected=face is not None,
            pose_detected=pose is not None,
            multiple_faces=multiple,
            session_duration_sec=round(elapsed, 1),
            fps=round(self._fps, 1),
            camera_active=True,
            calibration={
                **self.calibration_progress(),
                "posture_calibrated": self._posture_analyzer.has_baseline,
                "distance_calibrated": self._distance_estimator.is_calibrated,
            },
            message=message,
            preview_jpeg=image_b64,
        )

    @property
    def _fps(self) -> float:
        return self._stats.frame_count / max(self._elapsed(), 1.0)

    def _update_session_stats(self, posture, eye, distance, now) -> None:
        stats = self._stats
        if stats.last_frame_at is not None:
            delta = min(1.0, max(0.0, now - stats.last_frame_at))
            if posture.status not in (PostureStatus.GOOD, PostureStatus.UNKNOWN):
                stats.poor_posture_seconds += delta
            if distance.status == DistanceStatus.TOO_CLOSE:
                stats.too_close_seconds += delta
        stats.last_frame_at = now
        stats.frame_count += 1
        if posture.score is not None:
            stats.posture_scores.append(posture.score)
        stats.blink_count = eye.blink_count
        stats.blink_rate = eye.blink_rate
        if eye.eye_state != "UNKNOWN":
            stats.blink_rates.append(eye.blink_rate)
        stats.eye_fatigue_risk = eye.eye_fatigue_risk.value
        stats.prolonged_closures = eye.prolonged_closure_count
        if distance.distance_cm is not None:
            stats.distance_readings.append(distance.distance_cm)

    def _generate_alerts(self, posture_status, eye_risk, distance_status, now, elapsed) -> list[AlertData]:
        alerts = []
        if self.current_session_id is None:
            return alerts
        conditions = (
            ("POSTURE", self._posture_temporal, posture_status not in (PostureStatus.GOOD, PostureStatus.UNKNOWN),
             f"Posture deviation detected ({posture_status.value})."),
            ("DISTANCE", self._distance_temporal, distance_status in (DistanceStatus.TOO_CLOSE, DistanceStatus.WARNING),
             f"Approximate screen distance is {distance_status.value.lower().replace('_', ' ')}."),
            ("EYE", self._eye_temporal, eye_risk in (EyeFatigueRisk.MEDIUM, EyeFatigueRisk.HIGH),
             f"Eye Fatigue Risk Indicator is {eye_risk.value}. Consider resting your eyes."),
        )
        for category, temporal, bad, message in conditions:
            if temporal.update(bad, now):
                alert = self._alert_engine.create(category, "WARNING", message, self.current_session_id, now)
                if alert:
                    alerts.append(alert)
        if elapsed >= settings.BREAK_INTERVAL_MIN * 60 and not self._break_alerted:
            alert = self._alert_engine.create(
                "BREAK", "INFO", "You have been monitoring for a while. Consider taking a short break.",
                self.current_session_id, now, cooldown_seconds=float("inf"),
            )
            if alert:
                alerts.append(alert)
                self._break_alerted = True
        for alert in alerts:
            self._stats.alert_counts[alert.alert_type] = self._stats.alert_counts.get(alert.alert_type, 0) + 1
        return alerts

    @staticmethod
    def _annotate(frame, pose, face) -> Optional[bytes]:
        image = frame.copy()
        h, w = image.shape[:2]
        if pose:
            points = {}
            for name in ("NOSE", "LEFT_EAR", "RIGHT_EAR", "LEFT_SHOULDER", "RIGHT_SHOULDER"):
                item = pose.get(name)
                if item:
                    point = (int(item["x"] * w), int(item["y"] * h))
                    points[name] = point
                    cv2.circle(image, point, 5, (58, 210, 135), -1)
            if "LEFT_SHOULDER" in points and "RIGHT_SHOULDER" in points:
                cv2.line(image, points["LEFT_SHOULDER"], points["RIGHT_SHOULDER"], (58, 210, 135), 2)
        if face:
            for point in face.get("eye_landmark_points_px", []):
                cv2.circle(image, (int(point[0]), int(point[1])), 2, (60, 170, 255), -1)
            for key in ("left_iris_px", "right_iris_px"):
                point = face.get(key)
                if point:
                    cv2.circle(image, (int(point[0]), int(point[1])), 4, (60, 170, 255), -1)
        ok, encoded = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 75])
        return encoded.tobytes() if ok else None

    def get_status(self) -> dict[str, Any]:
        return {
            "is_monitoring": self.is_running,
            "session_id": self.current_session_id,
            "posture_calibrated": self._posture_analyzer.has_baseline,
            "distance_calibrated": self._distance_estimator.is_calibrated,
            "distance_cameras": list(self._distance_calibrations.keys()),
            "calibration": self.calibration_progress(),
            "camera_id": self._camera_id,
            "camera_type": self._camera_type,
            "camera_active": self.is_running,
        }

    def close(self) -> None:
        if self._pose_detector:
            self._pose_detector.close()
            self._pose_detector = None
        if self._face_detector:
            self._face_detector.close()
            self._face_detector = None


monitoring_service = MonitoringService.get_instance()
