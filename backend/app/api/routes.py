from __future__ import annotations

import asyncio
import base64
import binascii
import hmac
import json
import logging
import time
from datetime import datetime, time as datetime_time, timedelta
from typing import Optional

import cv2
import numpy as np
from fastapi import APIRouter, Depends, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import ACCESS_COOKIE_MAX_AGE, ACCESS_COOKIE_NAME, configured_secret, create_access_cookie, has_valid_access_cookie, require_auth
from app.config import settings
from app.database.database import AsyncSessionLocal, get_db
from app.database.models import Alert, Calibration, DistanceMetric, EyeMetric, PostureMetric, Session, Settings
from app.database.repositories import CalibrationRepository
from app.schemas.settings import SettingsRead, SettingsUpdate
from app.schemas.monitoring import CalibrationRequest, MonitoringStartRequest
from app.services.monitoring_service import monitoring_service

logger = logging.getLogger(__name__)
auth_router = APIRouter(prefix="/api/auth")
router = APIRouter(prefix="/api", dependencies=[Depends(require_auth)])
websocket_router = APIRouter()
METRIC_SAVE_INTERVAL_SECONDS = 30
_last_metric_save: dict[int, float] = {}
DEFAULT_PREFERENCES = SettingsRead().model_dump()


class LoginRequest(BaseModel):
    pin: Optional[str] = Field(default=None, pattern=r"^[0-9]{8,12}$")
    password: Optional[str] = None


@auth_router.get("/status")
async def auth_status(request: Request):
    return {
        "required": bool(configured_secret()),
        "authenticated": has_valid_access_cookie(request.cookies.get(ACCESS_COOKIE_NAME)),
        "credential_type": "pin" if settings.APP_PIN else "password",
    }


@auth_router.post("/login")
async def auth_login(payload: LoginRequest):
    password = configured_secret()
    supplied_credential = payload.pin if settings.APP_PIN else payload.password
    if password and (supplied_credential is None or not hmac.compare_digest(supplied_credential, password)):
        raise HTTPException(status_code=401, detail="Incorrect PIN or password.")

    response = JSONResponse({"authenticated": True})
    if password:
        response.set_cookie(
            key=ACCESS_COOKIE_NAME,
            value=create_access_cookie(password),
            max_age=ACCESS_COOKIE_MAX_AGE,
            httponly=True,
            secure=settings.AUTH_COOKIE_SECURE,
            samesite="strict",
            path="/",
        )
    return response


@auth_router.post("/logout")
async def auth_logout():
    response = JSONResponse({"authenticated": False})
    response.delete_cookie(
        key=ACCESS_COOKIE_NAME,
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite="strict",
        path="/",
    )
    return response


async def _settings(db: AsyncSession) -> dict:
    row = await db.execute(select(Settings).where(Settings.key == "monitoring_preferences"))
    stored = row.scalar_one_or_none()
    if not stored:
        return DEFAULT_PREFERENCES.copy()
    try:
        return SettingsRead(**json.loads(stored.value)).model_dump()
    except (ValueError, TypeError):
        logger.exception("Stored SmartSitting preferences are invalid")
        raise HTTPException(status_code=500, detail="Saved settings are invalid. Update Settings to continue.")


@router.post("/monitoring/start")
async def start_monitoring(payload: Optional[MonitoringStartRequest] = None, db: AsyncSession = Depends(get_db)):
    if monitoring_service.is_running:
        raise HTTPException(status_code=409, detail="Monitoring is already active.")
    camera_id = (payload.camera_id if payload else None) or "default"
    preferences = await _settings(db)
    if preferences["camera_type"] == "unconfirmed":
        raise HTTPException(status_code=409, detail="Confirm whether the selected camera is built-in or external in Settings.")
    if camera_id != "default":
        preferences["camera_id"] = camera_id
    session = Session(start_time=datetime.utcnow())
    db.add(session)
    await db.commit()
    await db.refresh(session)
    try:
        monitoring_service.update_preferences(preferences)
        monitoring_service.start_monitoring(session.id)
    except Exception:
        await db.delete(session)
        await db.commit()
        raise
    return {"session_id": session.id, "message": "Monitoring session started.", "camera_id": camera_id}


@router.post("/monitoring/stop")
async def stop_monitoring(db: AsyncSession = Depends(get_db)):
    if not monitoring_service.is_running:
        raise HTTPException(status_code=409, detail="No monitoring session is active.")
    summary = monitoring_service.stop_monitoring()
    session = await db.get(Session, summary["session_id"])
    if session is None:
        raise HTTPException(status_code=404, detail="Monitoring session was not found.")
    for key, value in summary.items():
        if key != "session_id" and hasattr(session, key):
            setattr(session, key, value)
    session.end_time = datetime.utcnow()
    await db.commit()
    _last_metric_save.pop(session.id, None)
    return {"message": "Monitoring stopped. Session statistics saved.", "session": _session_data(session)}


@router.get("/monitoring/current")
async def current_monitoring():
    return monitoring_service.get_status()


@router.get("/sessions")
async def list_sessions(limit: int = Query(100, ge=1, le=500), db: AsyncSession = Depends(get_db)):
    rows = await db.execute(select(Session).order_by(Session.start_time.desc()).limit(limit))
    return [_session_data(row) for row in rows.scalars().all()]


@router.get("/sessions/{session_id}")
async def get_session(session_id: int, db: AsyncSession = Depends(get_db)):
    session = await db.get(Session, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found.")
    alerts = await db.execute(select(Alert).where(Alert.session_id == session_id).order_by(Alert.timestamp))
    return {**_session_data(session), "alerts": [_alert_data(row) for row in alerts.scalars().all()]}


def _session_data(row: Session) -> dict:
    return {
        "id": row.id, "start_time": row.start_time, "end_time": row.end_time,
        "duration_seconds": row.duration_seconds or 0,
        "average_posture_score": row.average_posture_score,
        "poor_posture_duration_seconds": row.poor_posture_duration_seconds or 0,
        "blink_count": row.blink_count or 0, "average_blink_rate": row.average_blink_rate,
        "eye_fatigue_risk": row.eye_fatigue_risk,
        "prolonged_closure_count": row.prolonged_closure_count or 0,
        "average_distance_cm": row.average_distance_cm,
        "minimum_distance_cm": row.minimum_distance_cm, "maximum_distance_cm": row.maximum_distance_cm,
        "too_close_duration_seconds": row.too_close_duration_seconds or 0,
        "posture_warning_count": row.posture_warning_count or 0,
        "eye_warning_count": row.eye_warning_count or 0,
        "distance_warning_count": row.distance_warning_count or 0,
        "alert_count": row.alert_count or 0, "break_count": row.break_count or 0,
    }


@router.get("/analytics/today")
async def analytics_today(db: AsyncSession = Depends(get_db)):
    return await _analytics(datetime.combine(datetime.utcnow().date(), datetime_time.min), db)


@router.get("/analytics/weekly")
async def analytics_weekly(db: AsyncSession = Depends(get_db)):
    return await _analytics(datetime.utcnow() - timedelta(days=7), db)


@router.get("/analytics/monthly")
async def analytics_monthly(db: AsyncSession = Depends(get_db)):
    return await _analytics(datetime.utcnow() - timedelta(days=30), db)


async def _analytics(start: datetime, db: AsyncSession) -> dict:
    result = await db.execute(select(Session).where(Session.start_time >= start, Session.end_time.is_not(None)).order_by(Session.start_time))
    sessions = list(result.scalars().all())
    ids = [row.id for row in sessions]
    if ids:
        p_result = await db.execute(select(PostureMetric).where(PostureMetric.session_id.in_(ids)).order_by(PostureMetric.timestamp))
        e_result = await db.execute(select(EyeMetric).where(EyeMetric.session_id.in_(ids)).order_by(EyeMetric.timestamp))
        d_result = await db.execute(select(DistanceMetric).where(DistanceMetric.session_id.in_(ids)).order_by(DistanceMetric.timestamp))
        a_result = await db.execute(select(Alert).where(Alert.session_id.in_(ids)))
        postures = list(p_result.scalars().all())
        eyes = list(e_result.scalars().all())
        distances = list(d_result.scalars().all())
        alerts = list(a_result.scalars().all())
    else:
        postures, eyes, distances, alerts = [], [], [], []
    scores = [metric.score for metric in postures if metric.status != "UNKNOWN"]
    distance_values = [metric.distance_cm for metric in distances if metric.distance_cm is not None]
    duration = sum(session.duration_seconds or 0 for session in sessions)
    good_count = sum(metric.status == "GOOD" for metric in postures)
    total_posture = sum(metric.status != "UNKNOWN" for metric in postures)
    trends = {}
    for session in sessions:
        trends[session.id] = {
            "date": session.start_time.isoformat(),
            "posture_score": session.average_posture_score,
            "distance_cm": session.average_distance_cm,
            "eye_risk": session.eye_fatigue_risk,
        }
    return {
        "period_start": start.isoformat(),
        "sessions": len(sessions),
        "total_work_seconds": duration,
        "average_session_seconds": duration / len(sessions) if sessions else 0,
        "average_posture_score": sum(scores) / len(scores) if scores else None,
        "good_posture_percent": 100 * good_count / total_posture if total_posture else None,
        "poor_posture_duration_seconds": sum(row.poor_posture_duration_seconds or 0 for row in sessions),
        "posture_warnings": sum(row.posture_warning_count or 0 for row in sessions),
        "blink_count": sum(row.blink_count or 0 for row in sessions),
        "blink_rate": sum(row.average_blink_rate for row in sessions if row.average_blink_rate is not None) / max(1, sum(row.average_blink_rate is not None for row in sessions)),
        "prolonged_closures": sum(row.prolonged_closure_count or 0 for row in sessions),
        "eye_alerts": sum(row.alert_type == "EYE" for row in alerts),
        "fatigue_risk_trend": [{"date": row.start_time.isoformat(), "risk": row.eye_fatigue_risk} for row in sessions],
        "average_distance_cm": sum(distance_values) / len(distance_values) if distance_values else None,
        "minimum_distance_cm": min(distance_values) if distance_values else None,
        "maximum_distance_cm": max(distance_values) if distance_values else None,
        "too_close_duration_seconds": sum(row.too_close_duration_seconds or 0 for row in sessions),
        "distance_warnings": sum(row.distance_warning_count or 0 for row in sessions),
        "posture_trend": [{"date": row.start_time.isoformat(), "score": row.average_posture_score} for row in sessions],
        "distance_trend": [{"date": row.start_time.isoformat(), "distance_cm": row.average_distance_cm} for row in sessions],
        "breaks": sum(row.break_count or 0 for row in sessions),
        "alerts": sum(row.alert_count or 0 for row in sessions),
    }


@router.get("/alerts")
async def get_alerts(limit: int = Query(50, ge=1, le=500), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Alert).order_by(Alert.timestamp.desc()).limit(limit))
    return [_alert_data(row) for row in result.scalars().all()]


@router.post("/alerts/{alert_id}/dismiss")
async def dismiss_alert(alert_id: int, db: AsyncSession = Depends(get_db)):
    alert = await db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.acknowledged = True
    await db.commit()
    return _alert_data(alert)


def _alert_data(row: Alert) -> dict:
    return {"id": row.id, "session_id": row.session_id, "type": row.alert_type,
            "severity": row.severity, "message": row.message, "timestamp": row.timestamp,
            "acknowledged": row.acknowledged}


@router.get("/settings", response_model=SettingsRead)
async def get_settings(db: AsyncSession = Depends(get_db)):
    return await _settings(db)


@router.put("/settings", response_model=SettingsRead)
async def update_settings(payload: SettingsUpdate, db: AsyncSession = Depends(get_db)):
    values = payload.model_dump(exclude_unset=True)
    if any(value is None for value in values.values()):
        raise HTTPException(status_code=422, detail="Settings values cannot be null.")
    if "camera_type" in values and values["camera_type"] not in {"builtin", "external", "unconfirmed"}:
        raise HTTPException(status_code=422, detail="Select built-in or external camera type.")
    if monitoring_service.is_running and "camera_id" in values and values["camera_id"] != monitoring_service.get_status()["camera_id"]:
        raise HTTPException(status_code=409, detail="Stop monitoring before changing cameras.")
    preferences = await _settings(db)
    preferences.update(values)
    validated = SettingsRead(**preferences).model_dump()
    row_result = await db.execute(select(Settings).where(Settings.key == "monitoring_preferences"))
    row = row_result.scalar_one_or_none()
    if row:
        row.value = json.dumps(validated)
        row.updated_at = datetime.utcnow()
    else:
        db.add(Settings(key="monitoring_preferences", value=json.dumps(validated)))
    await db.commit()
    monitoring_service.update_preferences(validated)
    return validated


@router.post("/calibration")
async def begin_calibration(payload: CalibrationRequest, db: AsyncSession = Depends(get_db)):
    if not monitoring_service.is_running:
        raise HTTPException(status_code=409, detail="Start monitoring before calibration.")
    preferences = await _settings(db)
    kind = payload.kind
    camera_id = payload.camera_id or preferences["camera_id"]
    if kind == "distance":
        camera_type = payload.camera_type or preferences["camera_type"]
        if camera_type == "unconfirmed":
            raise HTTPException(status_code=400, detail="Select a built-in or external camera before distance calibration.")
        distance = payload.known_distance_cm
        if distance is None:
            raise HTTPException(status_code=422, detail="Enter a known distance between 30 and 200 cm.")
        await _save_preference(db, {**preferences, "camera_id": camera_id, "camera_type": camera_type})
        known_distance = float(distance)
    else:
        known_distance = None
    try:
        monitoring_service.begin_calibration(kind, camera_id, known_distance)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"message": "Calibration started. Hold the requested position while 30 valid frames are collected.",
            **monitoring_service.calibration_progress()}


async def _save_preference(db, preferences):
    row_result = await db.execute(select(Settings).where(Settings.key == "monitoring_preferences"))
    row = row_result.scalar_one_or_none()
    if row:
        row.value = json.dumps(preferences)
    else:
        db.add(Settings(key="monitoring_preferences", value=json.dumps(preferences)))
    await db.commit()


@router.get("/calibration")
async def get_calibration():
    status = monitoring_service.get_status()
    return {
        "posture_calibrated": status["posture_calibrated"],
        "distance_calibrated": bool(status["distance_cameras"]),
        "distance_cameras": status["distance_cameras"],
        "progress": monitoring_service.calibration_progress(),
    }


async def _persist_frame_data(frame, now: float) -> None:
    session_id = frame.session_id
    if session_id is None:
        return
    should_save_metrics = now - _last_metric_save.get(session_id, 0) >= METRIC_SAVE_INTERVAL_SECONDS
    if not should_save_metrics and not frame.alerts:
        return
    async with AsyncSessionLocal() as db:
        timestamp = datetime.utcnow()
        if should_save_metrics:
            if frame.posture and frame.posture.score is not None:
                db.add(PostureMetric(
                    session_id=session_id, timestamp=timestamp, status=frame.posture.status.value,
                    score=frame.posture.score, shoulder_angle=frame.posture.shoulder_angle,
                    head_tilt=frame.posture.head_tilt, forward_head_offset=frame.posture.forward_head_offset,
                    slouch_indicator=frame.posture.slouch_indicator,
                    lateral_head_offset=frame.posture.lateral_head_offset,
                ))
            if frame.eye and frame.eye.avg_ear is not None:
                db.add(EyeMetric(
                    session_id=session_id, timestamp=timestamp, left_ear=frame.eye.left_ear,
                    right_ear=frame.eye.right_ear, blink_count=frame.eye.blink_count,
                    blink_rate=frame.eye.blink_rate, eye_fatigue_risk=frame.eye.eye_fatigue_risk.value,
                    prolonged_closure_count=frame.eye.prolonged_closure_count,
                ))
            if frame.distance and frame.distance.distance_cm is not None:
                db.add(DistanceMetric(session_id=session_id, timestamp=timestamp,
                                      distance_cm=frame.distance.distance_cm, status=frame.distance.status.value))
            _last_metric_save[session_id] = now
        alert_rows = []
        for alert in frame.alerts:
            row = Alert(session_id=session_id, timestamp=timestamp, alert_type=alert.alert_type,
                        severity=alert.severity, message=alert.message)
            db.add(row)
            alert_rows.append(row)
        if alert_rows:
            await db.flush()
            for frame_alert, stored_alert in zip(frame.alerts, alert_rows):
                frame_alert.id = stored_alert.id
        await db.commit()


async def _persist_calibration(calibration: dict) -> None:
    async with AsyncSessionLocal() as db:
        await CalibrationRepository(db).save(
            calibration["kind"], calibration["camera_id"], calibration["payload"]
        )


@websocket_router.websocket("/ws/monitoring")
async def monitoring_websocket(websocket: WebSocket):
    if not has_valid_access_cookie(websocket.cookies.get(ACCESS_COOKIE_NAME)):
        await websocket.close(code=1008, reason="Enter the site password to continue.")
        return
    await websocket.accept()
    if not monitoring_service.is_running:
        await websocket.send_json({"type": "error", "message": "Start monitoring before connecting the camera."})
        await websocket.close(code=1008)
        return
    await websocket.send_json({"type": "status", "data": monitoring_service.get_status()})
    try:
        while True:
            try:
                message = await websocket.receive_json()
            except (ValueError, json.JSONDecodeError):
                await websocket.send_json({"type": "error", "message": "Malformed WebSocket message."})
                continue
            if not isinstance(message, dict) or message.get("type") != "frame":
                await websocket.send_json({"type": "error", "message": "Expected a camera frame message."})
                continue
            encoded = message.get("image")
            if not isinstance(encoded, str) or len(encoded) > 5_000_000:
                await websocket.send_json({"type": "error", "message": "Camera frame is missing or too large."})
                continue
            try:
                image_bytes = base64.b64decode(encoded, validate=True)
                frame = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
                if frame is None:
                    raise ValueError("Image could not be decoded")
                camera_id = str(message.get("camera_id") or "default")
                processed = await asyncio.to_thread(monitoring_service.process_frame, frame, camera_id)
                await _persist_frame_data(processed, time.time())
                calibration = monitoring_service.completed_calibration
                if calibration:
                    await _persist_calibration(calibration)
                    monitoring_service.clear_completed_calibration()
                await websocket.send_json({"type": "frame", "data": processed.model_dump(mode="json")})
            except (binascii.Error, ValueError, cv2.error) as exc:
                await websocket.send_json({"type": "error", "message": f"Invalid camera frame: {exc}"})
            except FileNotFoundError as exc:
                logger.error("MediaPipe model unavailable: %s", exc)
                await websocket.send_json({"type": "error", "message": "Computer-vision model is not installed. Run the model download step in README.md."})
            except Exception:
                logger.exception("Frame processing failed")
                await websocket.send_json({"type": "error", "message": "Frame processing failed. Check lighting and try again."})
    except WebSocketDisconnect:
        logger.info("Monitoring WebSocket disconnected")


async def load_calibrations() -> None:
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Calibration))
        for row in result.scalars().all():
            try:
                payload = json.loads(row.payload)
                if row.kind == "posture":
                    monitoring_service.set_posture_calibration(payload)
                elif row.kind == "distance":
                    monitoring_service.set_distance_calibration(row.camera_id, payload["focal_length_px"])
            except (ValueError, KeyError, TypeError):
                logger.exception("Ignoring invalid %s calibration for camera %s", row.kind, row.camera_id)

