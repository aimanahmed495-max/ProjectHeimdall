"""Authenticated API persistence and validation for camera profiles."""

import pytest
from sqlalchemy import select

from backend.app.models import CameraState

CAMERA = {"camera_id": 41, "mode": "Active", "fps": 5, "resolution": "720p"}


def test_profile_persists_and_legacy_dormant_reset_clears_it(client, db_session):
    created = client.post("/camera-states", json=CAMERA)
    assert created.status_code == 201
    assert created.json()["detection_profile"] == "general"
    update = {**CAMERA, "detection_profile": "vehicle"}
    assert client.put("/camera-states/41", json=update).status_code == 200
    db_session.expire_all()
    row = db_session.scalar(select(CameraState).where(CameraState.camera_id == 41))
    assert row.detection_profile == "vehicle"
    assert client.get("/camera-states/41").json()["detection_profile"] == "vehicle"
    reset = client.put("/camera-states/41", json={**CAMERA, "mode": "Dormant"})
    assert reset.status_code == 200
    assert reset.json()["detection_profile"] == "general"


@pytest.mark.parametrize("profile", ["plate", "person", "", None])
def test_unknown_profiles_rejected_on_create_and_update(client, profile):
    assert client.post("/camera-states", json=CAMERA).status_code == 201
    invalid = {**CAMERA, "detection_profile": profile}
    assert client.post("/camera-states", json=invalid).status_code == 422
    assert client.put("/camera-states/41", json=invalid).status_code == 422
    assert client.get("/camera-states/41").json()["detection_profile"] == "general"


def test_dormant_vehicle_combination_rejected(client):
    assert client.post("/camera-states", json=CAMERA).status_code == 201
    invalid = {**CAMERA, "mode": "Dormant", "detection_profile": "vehicle"}
    assert client.post("/camera-states", json=invalid).status_code == 422
    assert client.put("/camera-states/41", json=invalid).status_code == 422


def test_profile_does_not_bypass_camera_auth(unauthenticated_client):
    update = {**CAMERA, "detection_profile": "vehicle"}
    assert unauthenticated_client.post("/camera-states", json=update).status_code == 401
    response = unauthenticated_client.put("/camera-states/41", json=update)
    assert response.status_code == 401
    assert unauthenticated_client.get("/camera-states/41").status_code == 401
