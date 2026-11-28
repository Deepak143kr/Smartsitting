from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import relationship

from app.database.database import Base


class Settings(Base):
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True, index=True)
    key = Column(String(128), unique=True, nullable=False, index=True)
    value = Column(Text, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class Session(Base):
    __tablename__ = "sessions"

    id = Column(Integer, primary_key=True, index=True)
    start_time = Column(DateTime, default=datetime.utcnow, nullable=False)
    end_time = Column(DateTime, nullable=True)
    duration_seconds = Column(Float, default=0.0)

    # Posture summary
    average_posture_score = Column(Float, nullable=True)
    poor_posture_duration_seconds = Column(Float, default=0.0)

    # Eye summary
    blink_count = Column(Integer, default=0)
    average_blink_rate = Column(Float, nullable=True)
    eye_fatigue_risk = Column(String(32), nullable=True)
    prolonged_closure_count = Column(Integer, default=0)

    # Distance summary
    average_distance_cm = Column(Float, nullable=True)
    minimum_distance_cm = Column(Float, nullable=True)
    maximum_distance_cm = Column(Float, nullable=True)
    too_close_duration_seconds = Column(Float, default=0.0)
    posture_warning_count = Column(Integer, default=0)
    eye_warning_count = Column(Integer, default=0)
    distance_warning_count = Column(Integer, default=0)

    # Misc
    alert_count = Column(Integer, default=0)
    break_count = Column(Integer, default=0)
    notes = Column(Text, nullable=True)

    # Relationships
    posture_metrics = relationship("PostureMetric", back_populates="session", cascade="all, delete-orphan")
    eye_metrics = relationship("EyeMetric", back_populates="session", cascade="all, delete-orphan")
    distance_metrics = relationship("DistanceMetric", back_populates="session", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="session", cascade="all, delete-orphan")


class PostureMetric(Base):
    __tablename__ = "posture_metrics"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    status = Column(String(32), nullable=False)
    score = Column(Integer, nullable=False)
    shoulder_angle = Column(Float, nullable=True)
    head_tilt = Column(Float, nullable=True)
    forward_head_offset = Column(Float, nullable=True)
    slouch_indicator = Column(Float, nullable=True)
    lateral_head_offset = Column(Float, nullable=True)

    session = relationship("Session", back_populates="posture_metrics")


class EyeMetric(Base):
    __tablename__ = "eye_metrics"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    left_ear = Column(Float, nullable=True)
    right_ear = Column(Float, nullable=True)
    blink_count = Column(Integer, default=0)
    blink_rate = Column(Float, nullable=True)
    eye_fatigue_risk = Column(String(32), nullable=True)
    prolonged_closure_count = Column(Integer, default=0)

    session = relationship("Session", back_populates="eye_metrics")


class DistanceMetric(Base):
    __tablename__ = "distance_metrics"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    distance_cm = Column(Float, nullable=True)
    status = Column(String(32), nullable=False)

    session = relationship("Session", back_populates="distance_metrics")


class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    alert_type = Column(String(64), nullable=False)   # "POSTURE" | "EYE" | "DISTANCE" | "BREAK"
    severity = Column(String(32), nullable=False)      # "INFO" | "WARNING" | "CRITICAL"
    message = Column(Text, nullable=False)
    acknowledged = Column(Boolean, default=False)

    session = relationship("Session", back_populates="alerts")


class Calibration(Base):
    __tablename__ = "calibrations"
    __table_args__ = (UniqueConstraint("kind", "camera_id", name="uq_calibration_kind_camera"),)

    id = Column(Integer, primary_key=True, index=True)
    kind = Column(String(32), nullable=False)
    camera_id = Column(String(256), nullable=False, default="default")
    payload = Column(Text, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
