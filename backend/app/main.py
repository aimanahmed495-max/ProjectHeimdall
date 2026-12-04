import logging
from typing import List

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from . import models, schemas
from .auth import get_current_user
from .auth import router as auth_router
from .cors_config import cors_allowed_origins
from .database import get_db
from .logging_config import RequestLoggingMiddleware, configure_logging
from .observability import init_sentry

configure_logging()
init_sentry()
logger = logging.getLogger("heimdall.api")

app = FastAPI(
    title="Heimdall Core API",
    version="0.2.0",
    description="Prototype API following Heimdall's five-table report design.",
)
app.include_router(auth_router)

# Allow the configured frontend origins (default: local Streamlit) to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(RequestLoggingMiddleware)


@app.get("/health", tags=["Health"])
def health_check(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))

    return {
        "status": "ok",
        "database": "connected",
    }


@app.get("/ready", tags=["Health"])
def readiness_check(db: Session = Depends(get_db)):
    """Report whether the service can serve traffic (database reachable)."""

    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.warning("readiness check failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not_ready"},
        )

    return {
        "status": "ready",
        "database": "connected",
    }


@app.post(
    "/sources",
    response_model=schemas.OsintSourceRead,
    status_code=status.HTTP_201_CREATED,
    tags=["OSINT Sources"],
    dependencies=[Depends(get_current_user)],
)
def create_source(
    source_data: schemas.OsintSourceCreate,
    db: Session = Depends(get_db),
):
    source = models.OsintSource(**source_data.model_dump())
    db.add(source)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A source with this name already exists.",
        )

    db.refresh(source)
    return source


@app.get(
    "/sources",
    response_model=List[schemas.OsintSourceRead],
    tags=["OSINT Sources"],
    dependencies=[Depends(get_current_user)],
)
def get_sources(db: Session = Depends(get_db)):
    statement = (
        select(models.OsintSource)
        .where(models.OsintSource.deleted_at.is_(None))
        .order_by(models.OsintSource.source_id)
    )
    return db.scalars(statement).all()


@app.get(
    "/sources/{source_id}",
    response_model=schemas.OsintSourceRead,
    tags=["OSINT Sources"],
    dependencies=[Depends(get_current_user)],
)
def get_source(
    source_id: int,
    db: Session = Depends(get_db),
):
    source = db.get(models.OsintSource, source_id)

    if source is None or source.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="OSINT source not found.",
        )

    return source


@app.delete(
    "/sources/{source_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["OSINT Sources"],
    dependencies=[Depends(get_current_user)],
)
def delete_source(
    source_id: int,
    db: Session = Depends(get_db),
):
    source = db.get(models.OsintSource, source_id)

    if source is None or source.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="OSINT source not found.",
        )

    source.deleted_at = func.now()
    db.commit()


@app.post(
    "/threat-events",
    response_model=schemas.ThreatEventRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Threat Events"],
    dependencies=[Depends(get_current_user)],
)
def create_threat_event(
    threat_data: schemas.ThreatEventCreate,
    db: Session = Depends(get_db),
):
    if threat_data.source_id is not None:
        source = db.get(models.OsintSource, threat_data.source_id)

        if source is None or source.deleted_at is not None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="OSINT source not found.",
            )

    if threat_data.camera_id is not None:
        camera_state = db.scalar(
            select(models.CameraState).where(
                models.CameraState.camera_id == threat_data.camera_id
            )
        )

        if camera_state is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Camera state not found.",
            )

    threat_event = models.ThreatEvent(**threat_data.model_dump())

    db.add(threat_event)
    db.commit()
    db.refresh(threat_event)

    return threat_event


@app.get(
    "/threat-events",
    response_model=List[schemas.ThreatEventRead],
    tags=["Threat Events"],
    dependencies=[Depends(get_current_user)],
)
def get_threat_events(db: Session = Depends(get_db)):
    statement = (
        select(models.ThreatEvent)
        .where(models.ThreatEvent.deleted_at.is_(None))
        .order_by(models.ThreatEvent.timestamp.desc())
    )
    return db.scalars(statement).all()


@app.get(
    "/threat-events/{event_id}",
    response_model=schemas.ThreatEventRead,
    tags=["Threat Events"],
    dependencies=[Depends(get_current_user)],
)
def get_threat_event(
    event_id: int,
    db: Session = Depends(get_db),
):
    threat_event = db.get(models.ThreatEvent, event_id)

    if threat_event is None or threat_event.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Threat event not found.",
        )

    return threat_event


@app.patch(
    "/threat-events/{event_id}",
    response_model=schemas.ThreatEventRead,
    tags=["Threat Events"],
    dependencies=[Depends(get_current_user)],
)
def update_threat_event(
    event_id: int,
    threat_data: schemas.ThreatEventUpdate,
    db: Session = Depends(get_db),
):
    threat_event = db.get(models.ThreatEvent, event_id)

    if threat_event is None or threat_event.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Threat event not found.",
        )

    for field, value in threat_data.model_dump(exclude_unset=True).items():
        setattr(threat_event, field, value)

    db.commit()
    db.refresh(threat_event)

    return threat_event


@app.delete(
    "/threat-events/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Threat Events"],
    dependencies=[Depends(get_current_user)],
)
def delete_threat_event(
    event_id: int,
    db: Session = Depends(get_db),
):
    threat_event = db.get(models.ThreatEvent, event_id)

    if threat_event is None or threat_event.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Threat event not found.",
        )

    threat_event.deleted_at = func.now()
    db.commit()


@app.post(
    "/alert-logs",
    response_model=schemas.AlertLogRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Alert Logs"],
    dependencies=[Depends(get_current_user)],
)
def create_alert_log(
    alert_data: schemas.AlertLogCreate,
    db: Session = Depends(get_db),
):
    threat_event = db.get(models.ThreatEvent, alert_data.event_id)

    if threat_event is None or threat_event.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Threat event not found.",
        )

    alert_log = models.AlertLog(**alert_data.model_dump())

    db.add(alert_log)
    db.commit()
    db.refresh(alert_log)

    return alert_log


@app.get(
    "/alert-logs",
    response_model=List[schemas.AlertLogRead],
    tags=["Alert Logs"],
    dependencies=[Depends(get_current_user)],
)
def get_alert_logs(db: Session = Depends(get_db)):
    statement = (
        select(models.AlertLog)
        .where(models.AlertLog.deleted_at.is_(None))
        .order_by(models.AlertLog.alert_time.desc())
    )
    return db.scalars(statement).all()


@app.get(
    "/alert-logs/{alert_id}",
    response_model=schemas.AlertLogRead,
    tags=["Alert Logs"],
    dependencies=[Depends(get_current_user)],
)
def get_alert_log(
    alert_id: int,
    db: Session = Depends(get_db),
):
    alert_log = db.get(models.AlertLog, alert_id)

    if alert_log is None or alert_log.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert log not found.",
        )

    return alert_log


@app.patch(
    "/alert-logs/{alert_id}",
    response_model=schemas.AlertLogRead,
    tags=["Alert Logs"],
    dependencies=[Depends(get_current_user)],
)
def update_alert_log(
    alert_id: int,
    alert_data: schemas.AlertLogUpdate,
    db: Session = Depends(get_db),
):
    alert_log = db.get(models.AlertLog, alert_id)

    if alert_log is None or alert_log.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert log not found.",
        )

    alert_log.acknowledged = alert_data.acknowledged

    db.commit()
    db.refresh(alert_log)

    return alert_log


@app.delete(
    "/alert-logs/{alert_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Alert Logs"],
    dependencies=[Depends(get_current_user)],
)
def delete_alert_log(
    alert_id: int,
    db: Session = Depends(get_db),
):
    alert_log = db.get(models.AlertLog, alert_id)

    if alert_log is None or alert_log.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert log not found.",
        )

    alert_log.deleted_at = func.now()
    db.commit()


@app.post(
    "/camera-states",
    response_model=schemas.CameraStateRead,
    status_code=status.HTTP_201_CREATED,
    tags=["Camera States"],
    dependencies=[Depends(get_current_user)],
)
def create_camera_state(
    camera_data: schemas.CameraStateCreate,
    db: Session = Depends(get_db),
):
    camera_state = models.CameraState(**camera_data.model_dump())

    db.add(camera_state)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A camera state with this camera ID already exists.",
        )

    db.refresh(camera_state)
    return camera_state


@app.get(
    "/camera-states",
    response_model=List[schemas.CameraStateRead],
    tags=["Camera States"],
    dependencies=[Depends(get_current_user)],
)
def get_camera_states(db: Session = Depends(get_db)):
    statement = select(models.CameraState).order_by(
        models.CameraState.timestamp.desc(),
    )
    return db.scalars(statement).all()


@app.get(
    "/camera-states/{camera_id}",
    response_model=schemas.CameraStateRead,
    tags=["Camera States"],
    dependencies=[Depends(get_current_user)],
)
def get_camera_state(
    camera_id: int,
    db: Session = Depends(get_db),
):
    camera_state = db.scalar(
        select(models.CameraState).where(models.CameraState.camera_id == camera_id)
    )

    if camera_state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera state not found.",
        )

    return camera_state


@app.put(
    "/camera-states/{camera_id}",
    response_model=schemas.CameraStateRead,
    tags=["Camera States"],
    dependencies=[Depends(get_current_user)],
)
def update_camera_state(
    camera_id: int,
    camera_data: schemas.CameraStateUpdate,
    db: Session = Depends(get_db),
):
    camera_state = db.scalar(
        select(models.CameraState).where(models.CameraState.camera_id == camera_id)
    )

    if camera_state is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Camera state not found.",
        )

    camera_state.mode = camera_data.mode
    camera_state.fps = camera_data.fps
    camera_state.resolution = camera_data.resolution
    camera_state.detection_profile = camera_data.detection_profile
    camera_state.timestamp = func.now()

    db.commit()
    db.refresh(camera_state)

    return camera_state


@app.post(
    "/system-logs",
    response_model=schemas.SystemLogRead,
    status_code=status.HTTP_201_CREATED,
    tags=["System Logs"],
    dependencies=[Depends(get_current_user)],
)
def create_system_log(
    log_data: schemas.SystemLogCreate,
    db: Session = Depends(get_db),
):
    if log_data.event_id is not None:
        threat_event = db.get(models.ThreatEvent, log_data.event_id)

        if threat_event is None or threat_event.deleted_at is not None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Threat event not found.",
            )

    system_log = models.SystemLog(**log_data.model_dump())

    db.add(system_log)
    db.commit()
    db.refresh(system_log)

    return system_log


@app.get(
    "/system-logs",
    response_model=List[schemas.SystemLogRead],
    tags=["System Logs"],
    dependencies=[Depends(get_current_user)],
)
def get_system_logs(db: Session = Depends(get_db)):
    statement = select(models.SystemLog).order_by(
        models.SystemLog.log_time.desc(),
    )
    return db.scalars(statement).all()
