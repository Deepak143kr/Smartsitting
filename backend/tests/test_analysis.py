import asyncio
import json

import numpy as np
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.analysis.distance_analyzer import DistanceAnalyzer, DistanceStatus
from app.analysis.eye_analyzer import EyeAnalyzer, EyeFatigueRisk
from app.analysis.posture_analyzer import PostureAnalyzer, PostureStatus
from app.analysis.scoring import compute_wellness_score
from app.cv.distance_estimator import DistanceEstimator
from app.database.database import Base
from app.database.repositories import CalibrationRepository
from app.services.alert_engine import AlertEngine
from app.services.monitoring_service import MonitoringService


def upright_landmarks():
    return {
        "NOSE": {"x": 0.50, "y": 0.30, "z": 0.0, "visibility": 1.0},
        "LEFT_EAR": {"x": 0.42, "y": 0.20, "z": 0.0, "visibility": 1.0},
        "RIGHT_EAR": {"x": 0.58, "y": 0.20, "z": 0.0, "visibility": 1.0},
        "LEFT_SHOULDER": {"x": 0.40, "y": 0.45, "z": 0.0, "visibility": 1.0},
        "RIGHT_SHOULDER": {"x": 0.60, "y": 0.45, "z": 0.0, "visibility": 1.0},
    }


def test_head_displacement_and_angle_geometry():
    analyzer = PostureAnalyzer()
    geometry = analyzer.geometry(upright_landmarks())
    assert geometry.forward_head_offset == 0
    assert geometry.shoulder_angle == 0
    assert geometry.head_tilt == 0

    moved = upright_landmarks()
    moved["NOSE"]["x"] = 0.55
    geometry = analyzer.geometry(moved)
    assert geometry.lateral_head_offset == pytest.approx(0.25)
    moved["NOSE"]["z"] = -0.05
    assert analyzer.geometry(moved).forward_head_offset == pytest.approx(0.25)
    moved["RIGHT_SHOULDER"]["y"] = 0.49
    geometry = analyzer.geometry(moved)
    assert geometry.shoulder_angle > 10


def test_posture_calibration_score_and_unknown_landmarks():
    analyzer = PostureAnalyzer()
    sample = upright_landmarks()
    assert analyzer.calibrate_from_samples([sample.copy() for _ in range(30)])
    baseline = analyzer.classify_posture(sample)
    assert baseline.status == PostureStatus.GOOD
    assert baseline.score == 100

    natural = upright_landmarks()
    natural["NOSE"]["z"] -= 0.01
    assert analyzer.classify_posture(natural).score == 100

    small_change = upright_landmarks()
    small_change["NOSE"]["z"] -= 0.014
    small_score = analyzer.classify_posture(small_change).score
    assert 97 <= small_score <= 100

    slight_slouch = upright_landmarks()
    for name in ("NOSE", "LEFT_EAR", "RIGHT_EAR"):
        slight_slouch[name]["y"] += 0.012
    slouch_result = analyzer.classify_posture(slight_slouch)
    assert slouch_result.slouch_indicator > analyzer.VERTICAL_TOLERANCE
    assert 90 <= slouch_result.score < 100

    deeper_slouch = upright_landmarks()
    for name in ("NOSE", "LEFT_EAR", "RIGHT_EAR"):
        deeper_slouch[name]["y"] += 0.03
    assert analyzer.classify_posture(deeper_slouch).status == PostureStatus.SLOUCHING

    deviated = upright_landmarks()
    deviated["NOSE"]["z"] -= 0.06
    result = analyzer.classify_posture(deviated)
    assert result.score < 100
    assert result.score > 0
    assert result.status == PostureStatus.FORWARD_HEAD

    early_forward = upright_landmarks()
    early_forward["NOSE"]["z"] -= 0.018
    early_result = analyzer.classify_posture(early_forward)
    assert early_result.details["forward_deviation"] == pytest.approx(0.09)
    assert early_result.status == PostureStatus.FORWARD_HEAD
    assert 90 <= early_result.score < 100

    forward_head = upright_landmarks()
    forward_head["NOSE"]["z"] -= 0.026
    forward_result = analyzer.classify_posture(forward_head)
    assert forward_result.status == PostureStatus.FORWARD_HEAD
    assert 70 <= forward_result.score <= 90
    assert analyzer.classify_posture(None).status == PostureStatus.UNKNOWN
    low_confidence = upright_landmarks()
    low_confidence["LEFT_SHOULDER"]["visibility"] = 0.1
    assert analyzer.classify_posture(low_confidence).score is None


def test_posture_calibration_handles_camera_angle_wraparound():
    base = upright_landmarks()
    base["LEFT_EAR"]["x"], base["RIGHT_EAR"]["x"] = 0.58, 0.42
    base["LEFT_SHOULDER"]["x"], base["RIGHT_SHOULDER"]["x"] = 0.60, 0.40
    rng = np.random.default_rng(42)
    samples = []
    for _ in range(30):
        sample = {name: point.copy() for name, point in base.items()}
        for point in sample.values():
            point["x"] += rng.normal(0, 0.002)
            point["y"] += rng.normal(0, 0.002)
            point["z"] += rng.normal(0, 0.002)
        samples.append(sample)

    analyzer = PostureAnalyzer()
    assert analyzer.calibrate_from_samples(samples)
    assert abs(analyzer.baseline.shoulder_angle) < 2
    assert abs(analyzer.baseline.head_tilt) < 2
    assert all(analyzer.classify_posture(sample).score == 100 for sample in samples)


def test_outdated_posture_calibration_requires_recalibration():
    service = MonitoringService()
    analyzer = service._posture_analyzer
    baseline = analyzer.geometry(upright_landmarks())
    payload = baseline.__dict__.copy()

    service.set_posture_calibration(payload)
    assert not analyzer.has_baseline

    service.set_posture_calibration({
        **payload,
        "calibration_version": PostureAnalyzer.CALIBRATION_VERSION,
    })
    assert analyzer.has_baseline


def test_posture_score_smoothing_reduces_single_frame_spikes():
    service = MonitoringService()

    assert service._smooth_posture_score(100, 0.0) == 100
    one_frame_dip = service._smooth_posture_score(0, 0.2)
    assert one_frame_dip == 82
    recovery = service._smooth_posture_score(100, 0.4)
    assert one_frame_dip < recovery < 100


def test_ear_blink_transition_and_prolonged_closure():
    points = [np.array([0.0, 0.0]), np.array([1.0, 1.0]), np.array([2.0, 1.0]),
              np.array([4.0, 0.0]), np.array([2.0, -1.0]), np.array([1.0, -1.0])]
    assert EyeAnalyzer.compute_ear(points) == pytest.approx(0.5)

    one_sample_dip = EyeAnalyzer()
    closed = one_sample_dip.update((0.22, 0.22), timestamp=1.0)
    assert closed.eye_state == "CLOSED"
    result = one_sample_dip.update((0.3, 0.3), timestamp=1.1)
    assert result.blink_count == 1

    one_sample_closure = EyeAnalyzer()
    closed = one_sample_closure.update((0.12, 0.12), timestamp=1.5)
    assert closed.eye_state == "CLOSED"
    result = one_sample_closure.update((0.3, 0.3), timestamp=1.6)
    assert result.blink_count == 1

    short_blink = EyeAnalyzer()
    short_blink.update((0.1, 0.1), timestamp=2.0)
    closed = short_blink.update((0.1, 0.1), timestamp=2.1)
    assert closed.eye_state == "CLOSED"
    result = short_blink.update((0.3, 0.3), timestamp=2.2)
    assert result.blink_count == 1

    brief_noise = EyeAnalyzer()
    brief_noise.update((0.1, 0.1), timestamp=3.0)
    result = brief_noise.update((0.3, 0.3), timestamp=3.05)
    assert result.blink_count == 0

    analyzer = EyeAnalyzer()
    analyzer.update((0.1, 0.1), timestamp=1.0)
    analyzer.update((0.1, 0.1), timestamp=1.1)
    result = analyzer.update((0.3, 0.3), timestamp=1.25)
    assert result.blink_count == 1
    assert result.eye_state == "OPEN"

    analyzer.reset()
    for frame in range(24):
        result = analyzer.update((0.1, 0.1), timestamp=10 + frame * 0.1)
    assert result.is_prolonged_closure
    assert result.prolonged_closure_count == 1
    result = analyzer.update((0.3, 0.3), timestamp=12.5)
    assert result.blink_count == 0
    assert result.prolonged_closure_count == 1


def test_distance_estimation_calibration_and_classification():
    estimator = DistanceEstimator()
    face = {"iris_distance_px": 42.0, "frame_width": 640}
    expected = DistanceEstimator.focal_length(640) * 6.3 / 42.0
    assert abs(estimator.estimate(face) - expected) < 0.1

    assert estimator.calibrate(face, 60.0)
    assert abs(estimator.estimate({"iris_distance_px": 84.0, "frame_width": 640}) - 30.0) < 0.1
    analyzer = DistanceAnalyzer()
    assert analyzer.classify_distance(39.9) == DistanceStatus.TOO_CLOSE
    assert analyzer.classify_distance(40.0) == DistanceStatus.WARNING
    assert analyzer.classify_distance(54.9) == DistanceStatus.WARNING
    assert analyzer.classify_distance(55.0) == DistanceStatus.SAFE
    assert analyzer.classify_distance(None) == DistanceStatus.UNKNOWN


def test_alert_cooldown_and_wellness_score():
    alerts = AlertEngine(cooldown_seconds=30)
    assert alerts.create("POSTURE", "WARNING", "Adjust posture.", 1, 10.0) is not None
    assert alerts.create("POSTURE", "WARNING", "Adjust posture.", 1, 20.0) is None
    assert alerts.create("POSTURE", "WARNING", "Adjust posture.", 1, 40.0) is not None
    assert 0 <= compute_wellness_score(100, EyeFatigueRisk.LOW, DistanceStatus.SAFE, 0) <= 100
    assert np.isfinite(DistanceEstimator.focal_length(640))


def test_posture_calibration_database_persistence():
    async def verify():
        engine = create_async_engine("sqlite+aiosqlite://")
        try:
            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
            sessions = async_sessionmaker(engine, expire_on_commit=False)
            payload = {
                "shoulder_angle": 0.0, "head_tilt": 0.0,
                "forward_head_offset": 0.0, "nose_y": 0.3,
                "shoulder_mid_y": 0.45, "head_shoulder_vertical": 1.25,
                "shoulder_width": 0.2, "lateral_head_offset": 0.0,
            }
            async with sessions() as db:
                repository = CalibrationRepository(db)
                await repository.save("posture", "global", payload)
                saved = await repository.get("posture", "global")
                assert saved is not None
                assert json.loads(saved.payload) == payload
        finally:
            await engine.dispose()

    asyncio.run(verify())
