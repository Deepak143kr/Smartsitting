from __future__ import annotations

import json
from datetime import datetime
from typing import List, Optional

from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database.models import (
    Alert,
    Calibration,
    DistanceMetric,
    EyeMetric,
    PostureMetric,
    Session,
    Settings,
)


# ---------------------------------------------------------------------------
# Settings Repository
# ---------------------------------------------------------------------------

class SettingsRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, key: str) -> Optional[str]:
        result = await self.db.execute(select(Settings).where(Settings.key == key))
        row = result.scalar_one_or_none()
        return row.value if row else None

    async def set(self, key: str, value: str) -> Settings:
        result = await self.db.execute(select(Settings).where(Settings.key == key))
        row = result.scalar_one_or_none()
        if row:
            row.value = value
            row.updated_at = datetime.utcnow()
        else:
            row = Settings(key=key, value=value, updated_at=datetime.utcnow())
            self.db.add(row)
        await self.db.commit()
        await self.db.refresh(row)
        return row

    async def get_all(self) -> List[Settings]:
        result = await self.db.execute(select(Settings))
        return list(result.scalars().all())


# ---------------------------------------------------------------------------
# Session Repository
# ---------------------------------------------------------------------------

class SessionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create(self, start_time: Optional[datetime] = None) -> Session:
        session = Session(start_time=start_time or datetime.utcnow())
        self.db.add(session)
        await self.db.commit()
        await self.db.refresh(session)
        return session

    async def update(self, session_id: int, **kwargs) -> Optional[Session]:
        result = await self.db.execute(select(Session).where(Session.id == session_id))
        row = result.scalar_one_or_none()
        if row is None:
            return None
        for k, v in kwargs.items():
            setattr(row, k, v)
        await self.db.commit()
        await self.db.refresh(row)
        return row

    async def get_by_id(self, session_id: int) -> Optional[Session]:
        result = await self.db.execute(select(Session).where(Session.id == session_id))
        return result.scalar_one_or_none()

    async def get_all(self) -> List[Session]:
        result = await self.db.execute(select(Session).order_by(Session.start_time.desc()))
        return list(result.scalars().all())

    async def get_recent(self, limit: int = 10) -> List[Session]:
        result = await self.db.execute(
            select(Session).order_by(Session.start_time.desc()).limit(limit)
        )
        return list(result.scalars().all())

    async def delete(self, session_id: int) -> bool:
        result = await self.db.execute(select(Session).where(Session.id == session_id))
        row = result.scalar_one_or_none()
        if row is None:
            return False
        await self.db.delete(row)
        await self.db.commit()
        return True


# ---------------------------------------------------------------------------
# Metrics Repository
# ---------------------------------------------------------------------------

class MetricsRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def save_posture(
        self,
        session_id: int,
        status: str,
        score: int,
        shoulder_angle: Optional[float] = None,
        head_tilt: Optional[float] = None,
        forward_head_offset: Optional[float] = None,
        slouch_indicator: Optional[float] = None,
        timestamp: Optional[datetime] = None,
    ) -> PostureMetric:
        metric = PostureMetric(
            session_id=session_id,
            timestamp=timestamp or datetime.utcnow(),
            status=status,
            score=score,
            shoulder_angle=shoulder_angle,
            head_tilt=head_tilt,
            forward_head_offset=forward_head_offset,
            slouch_indicator=slouch_indicator,
        )
        self.db.add(metric)
        await self.db.commit()
        await self.db.refresh(metric)
        return metric

    async def save_eye(
        self,
        session_id: int,
        blink_count: int,
        blink_rate: float,
        eye_fatigue_risk: str,
        left_ear: Optional[float] = None,
        right_ear: Optional[float] = None,
        timestamp: Optional[datetime] = None,
    ) -> EyeMetric:
        metric = EyeMetric(
            session_id=session_id,
            timestamp=timestamp or datetime.utcnow(),
            left_ear=left_ear,
            right_ear=right_ear,
            blink_count=blink_count,
            blink_rate=blink_rate,
            eye_fatigue_risk=eye_fatigue_risk,
        )
        self.db.add(metric)
        await self.db.commit()
        await self.db.refresh(metric)
        return metric

    async def save_distance(
        self,
        session_id: int,
        distance_cm: Optional[float],
        status: str,
        timestamp: Optional[datetime] = None,
    ) -> DistanceMetric:
        metric = DistanceMetric(
            session_id=session_id,
            timestamp=timestamp or datetime.utcnow(),
            distance_cm=distance_cm,
            status=status,
        )
        self.db.add(metric)
        await self.db.commit()
        await self.db.refresh(metric)
        return metric

    async def get_session_metrics(self, session_id: int) -> dict:
        """Return aggregated metrics for a session."""
        posture_res = await self.db.execute(
            select(
                func.avg(PostureMetric.score).label("avg_score"),
                func.count(PostureMetric.id).label("count"),
            ).where(PostureMetric.session_id == session_id)
        )
        posture_row = posture_res.one()

        eye_res = await self.db.execute(
            select(
                func.max(EyeMetric.blink_count).label("total_blinks"),
                func.avg(EyeMetric.blink_rate).label("avg_rate"),
            ).where(EyeMetric.session_id == session_id)
        )
        eye_row = eye_res.one()

        dist_res = await self.db.execute(
            select(
                func.avg(DistanceMetric.distance_cm).label("avg_dist"),
            ).where(DistanceMetric.session_id == session_id)
        )
        dist_row = dist_res.one()

        return {
            "avg_posture_score": posture_row.avg_score,
            "posture_metric_count": posture_row.count,
            "total_blinks": eye_row.total_blinks,
            "avg_blink_rate": eye_row.avg_rate,
            "avg_distance_cm": dist_row.avg_dist,
        }


# ---------------------------------------------------------------------------
# Alert Repository
# ---------------------------------------------------------------------------

class AlertRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def create_alert(
        self,
        session_id: int,
        alert_type: str,
        severity: str,
        message: str,
        timestamp: Optional[datetime] = None,
    ) -> Alert:
        alert = Alert(
            session_id=session_id,
            timestamp=timestamp or datetime.utcnow(),
            alert_type=alert_type,
            severity=severity,
            message=message,
            acknowledged=False,
        )
        self.db.add(alert)
        await self.db.commit()
        await self.db.refresh(alert)
        return alert

    async def get_session_alerts(self, session_id: int) -> List[Alert]:
        result = await self.db.execute(
            select(Alert)
            .where(Alert.session_id == session_id)
            .order_by(Alert.timestamp.desc())
        )
        return list(result.scalars().all())

    async def get_recent_alerts(self, limit: int = 20, session_id: Optional[int] = None) -> List[Alert]:
        q = select(Alert).order_by(Alert.timestamp.desc()).limit(limit)
        if session_id is not None:
            q = q.where(Alert.session_id == session_id)
        result = await self.db.execute(q)
        return list(result.scalars().all())

    async def acknowledge(self, alert_id: int) -> Optional[Alert]:
        result = await self.db.execute(select(Alert).where(Alert.id == alert_id))
        row = result.scalar_one_or_none()
        if row is None:
            return None
        row.acknowledged = True
        await self.db.commit()
        await self.db.refresh(row)
        return row


class CalibrationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def save(self, kind: str, camera_id: str, payload: dict) -> Calibration:
        result = await self.db.execute(
            select(Calibration).where(
                Calibration.kind == kind, Calibration.camera_id == camera_id
            )
        )
        row = result.scalar_one_or_none()
        if row:
            row.payload = json.dumps(payload)
            row.updated_at = datetime.utcnow()
        else:
            row = Calibration(kind=kind, camera_id=camera_id, payload=json.dumps(payload))
            self.db.add(row)
        await self.db.commit()
        await self.db.refresh(row)
        return row

    async def get(self, kind: str, camera_id: str) -> Optional[Calibration]:
        result = await self.db.execute(
            select(Calibration).where(
                Calibration.kind == kind, Calibration.camera_id == camera_id
            )
        )
        return result.scalar_one_or_none()
