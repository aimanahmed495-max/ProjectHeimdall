from datetime import datetime
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


class User(Base):
    __tablename__ = "users"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
        index=True,
    )
    password_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default="true",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class OsintSource(Base):
    __tablename__ = "osint_sources"
    __table_args__ = (
        CheckConstraint(
            "reliability_score >= 0 AND reliability_score <= 1",
            name="ck_osint_sources_reliability_range",
        ),
    )

    source_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_name: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        nullable=False,
    )
    source_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )
    url: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    reliability_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    threat_events: Mapped[List["ThreatEvent"]] = relationship(
        back_populates="osint_source",
    )


class ThreatEvent(Base):
    __tablename__ = "threat_events"
    __table_args__ = (
        CheckConstraint(
            "confidence_score >= 0 AND confidence_score <= 1",
            name="ck_threat_events_confidence_range",
        ),
        CheckConstraint(
            "source_id IS NOT NULL OR camera_id IS NOT NULL",
            name="ck_threat_events_has_origin",
        ),
    )

    event_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(
            "osint_sources.source_id",
            name="fk_threat_events_source_id_osint_sources",
            ondelete="RESTRICT",
        ),
        nullable=True,
        index=True,
    )
    object_class: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )
    confidence_score: Mapped[float] = mapped_column(
        Float,
        nullable=False,
    )
    camera_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(
            "camera_states.camera_id",
            name="fk_threat_events_camera_id_camera_states",
            ondelete="RESTRICT",
        ),
        nullable=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="Pending",
        server_default="Pending",
        index=True,
    )
    corroborated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    osint_source: Mapped[Optional["OsintSource"]] = relationship(
        back_populates="threat_events",
    )
    camera_state: Mapped[Optional["CameraState"]] = relationship(
        back_populates="threat_events",
    )
    alert_logs: Mapped[List["AlertLog"]] = relationship(
        back_populates="threat_event",
    )
    system_logs: Mapped[List["SystemLog"]] = relationship(
        back_populates="threat_event",
    )


class AlertLog(Base):
    __tablename__ = "alert_logs"

    alert_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[int] = mapped_column(
        ForeignKey(
            "threat_events.event_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
        index=True,
    )
    alert_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    alert_level: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        index=True,
    )
    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )
    acknowledged: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default="false",
    )
    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    threat_event: Mapped["ThreatEvent"] = relationship(
        back_populates="alert_logs",
    )


class CameraState(Base):
    __tablename__ = "camera_states"
    __table_args__ = (
        UniqueConstraint(
            "camera_id",
            name="uq_camera_states_camera_id",
        ),
        CheckConstraint(
            "detection_profile IN ('general', 'vehicle') "
            "AND (mode = 'Active' OR detection_profile = 'general')",
            name="ck_camera_states_detection_profile",
        ),
    )

    state_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    camera_id: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        index=True,
    )
    mode: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
    )
    detection_profile: Mapped[str] = mapped_column(
        String(20), nullable=False, default="general", server_default="general"
    )
    fps: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
    )
    resolution: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )
    timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    threat_events: Mapped[List["ThreatEvent"]] = relationship(
        back_populates="camera_state",
    )


class SystemLog(Base):
    __tablename__ = "system_logs"

    log_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(
            "threat_events.event_id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )
    log_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    module: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
    )
    message: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    threat_event: Mapped[Optional["ThreatEvent"]] = relationship(
        back_populates="system_logs",
    )
