from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator


class OsintSourceCreate(BaseModel):
    source_name: str = Field(min_length=1, max_length=100)
    source_type: str = Field(min_length=1, max_length=50)
    url: str = Field(min_length=1)
    reliability_score: float = Field(ge=0, le=1)


class UserCreate(BaseModel):
    username: str = Field(
        min_length=3,
        max_length=100,
        pattern=r"^[A-Za-z0-9_.-]+$",
    )
    password: str = Field(min_length=12, max_length=128)


class UserLogin(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=128)


class UserRead(BaseModel):
    user_id: int
    username: str
    is_active: bool
    created_at: datetime
    deleted_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class OsintSourceRead(OsintSourceCreate):
    source_id: int
    deleted_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ThreatEventCreate(BaseModel):
    source_id: Optional[int] = Field(default=None, gt=0)
    object_class: str = Field(min_length=1, max_length=100)
    confidence_score: float = Field(ge=0, le=1)
    camera_id: Optional[int] = Field(default=None, gt=0)
    status: str = Field(
        default="Pending",
        min_length=1,
        max_length=30,
    )

    @model_validator(mode="after")
    def require_event_origin(self) -> "ThreatEventCreate":
        """Require every event to originate from OSINT, a camera, or both."""

        if self.source_id is None and self.camera_id is None:
            raise ValueError(
                "A threat event requires a source_id, a camera_id, or both."
            )

        return self


class ThreatEventUpdate(BaseModel):
    status: Optional[str] = Field(default=None, min_length=1, max_length=30)
    corroborated_at: Optional[datetime] = None

    @model_validator(mode="after")
    def require_update_field(self) -> "ThreatEventUpdate":
        """Require at least one threat-event field to update."""

        if not self.model_fields_set:
            raise ValueError("At least one threat-event field must be provided.")

        if "status" in self.model_fields_set and self.status is None:
            raise ValueError("status cannot be null.")

        return self


class ThreatEventRead(ThreatEventCreate):
    event_id: int
    timestamp: datetime
    corroborated_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class AlertLogCreate(BaseModel):
    event_id: int = Field(gt=0)
    alert_level: str = Field(min_length=1, max_length=30)
    message: str = Field(min_length=1)
    acknowledged: bool = False


class AlertLogUpdate(BaseModel):
    acknowledged: bool


class AlertLogRead(AlertLogCreate):
    alert_id: int
    alert_time: datetime
    deleted_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class CameraStateBase(BaseModel):
    mode: str = Field(
        min_length=1,
        max_length=20,
        pattern="^(Dormant|Active)$",
    )
    fps: int = Field(gt=0)
    resolution: str = Field(min_length=1, max_length=30)
    detection_profile: Literal["general", "vehicle"] = "general"

    @model_validator(mode="after")
    def validate_detection_profile(self):
        """Reject a targeted profile on a Dormant camera."""
        if self.mode == "Dormant" and self.detection_profile != "general":
            raise ValueError("Dormant cameras must use the general detection profile.")
        return self


class CameraStateCreate(CameraStateBase):
    camera_id: int = Field(gt=0)


class CameraStateUpdate(CameraStateBase):
    pass


class CameraStateRead(CameraStateCreate):
    state_id: int
    timestamp: datetime

    model_config = ConfigDict(from_attributes=True)


class SystemLogCreate(BaseModel):
    event_id: Optional[int] = Field(default=None, gt=0)
    module: str = Field(min_length=1, max_length=50)
    message: str = Field(min_length=1)


class SystemLogRead(SystemLogCreate):
    log_id: int
    log_time: datetime

    model_config = ConfigDict(from_attributes=True)
