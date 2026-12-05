import base64

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.websockets import WebSocketDisconnect

from app import main as main_module
from app.config import Settings, settings as app_settings
from app.main import app
from app.services.monitoring_service import monitoring_service


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client
    if monitoring_service.is_running:
        monitoring_service.stop_monitoring()


def test_settings_and_session_rest_endpoints(client):
    settings_response = client.get("/api/settings")
    assert settings_response.status_code == 200
    assert settings_response.json()["posture_warning_duration_sec"] == 10

    updated = client.put("/api/settings", json={
        "posture_warning_duration_sec": 12,
        "distance_warning_cm": 55,
        "camera_type": "builtin",
    })
    assert updated.status_code == 200
    assert updated.json()["posture_warning_duration_sec"] == 12

    started = client.post("/api/monitoring/start", json={"camera_id": "test-camera"})
    assert started.status_code == 200
    session_id = started.json()["session_id"]
    assert client.get("/api/monitoring/current").json()["is_monitoring"] is True
    stopped = client.post("/api/monitoring/stop")
    assert stopped.status_code == 200
    assert stopped.json()["session"]["id"] == session_id
    assert client.get(f"/api/sessions/{session_id}").status_code == 200
    assert client.get("/api/analytics/today").status_code == 200


def test_builtin_camera_distance_calibration_can_start(client):
    client.put("/api/settings", json={"camera_type": "builtin"})
    started = client.post("/api/monitoring/start", json={"camera_id": "builtin-camera"})
    assert started.status_code == 200

    response = client.post("/api/calibration", json={
        "kind": "distance",
        "camera_id": "builtin-camera",
        "camera_type": "builtin",
        "known_distance_cm": 60,
    })

    assert response.status_code == 200
    assert response.json()["active"] is True
    assert response.json()["kind"] == "distance"
    assert response.json()["camera_id"] == "builtin-camera"
    assert client.post("/api/monitoring/stop").status_code == 200


def test_private_pin_protects_api_and_websocket(client, monkeypatch):
    monkeypatch.setattr(app_settings, "APP_PIN", "12345678")
    monkeypatch.setattr(app_settings, "APP_PASSWORD", None)

    assert client.get("/api/auth/status").json() == {
        "required": True,
        "authenticated": False,
        "credential_type": "pin",
    }
    assert client.get("/api/settings").status_code == 401

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/monitoring"):
            pass

    assert client.post("/api/auth/login", json={"pin": "87654321"}).status_code == 401
    assert client.post("/api/auth/login", json={"pin": "1234abcd"}).status_code == 422
    login = client.post("/api/auth/login", json={"pin": "12345678"})
    assert login.status_code == 200
    assert login.cookies.get("smartsitting_access")
    assert client.get("/api/settings").status_code == 200

    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/settings").status_code == 401


def test_legacy_password_login_remains_supported(client, monkeypatch):
    monkeypatch.setattr(app_settings, "APP_PIN", None)
    monkeypatch.setattr(app_settings, "APP_PASSWORD", "a-legacy-password-that-is-long-enough")

    assert client.get("/api/auth/status").json()["credential_type"] == "password"
    login = client.post("/api/auth/login", json={"password": "a-legacy-password-that-is-long-enough"})
    assert login.status_code == 200
    assert client.get("/api/settings").status_code == 200


@pytest.mark.parametrize("pin", ["1234567", "1234567890123", "abcdefgh", "１２３４５６７８"])
def test_app_pin_must_be_eight_to_twelve_ascii_digits(pin):
    with pytest.raises(ValidationError):
        Settings(APP_PIN=pin)


def test_frontend_routes_serve_the_spa_index(client, monkeypatch, tmp_path):
    index = tmp_path / "index.html"
    index.write_text("<html>SmartSitting</html>", encoding="utf-8")
    monkeypatch.setattr(main_module, "FRONTEND_INDEX", index)

    assert client.get("/").text == "<html>SmartSitting</html>"
    assert client.get("/analytics").text == "<html>SmartSitting</html>"
    assert client.get("/api/not-a-route").status_code == 404


def test_official_mediapipe_tasks_websocket_pipeline(client):
    client.put("/api/settings", json={"camera_type": "builtin"})
    started = client.post("/api/monitoring/start", json={"camera_id": "integration-camera"})
    assert started.status_code == 200
    image = np.zeros((240, 320, 3), dtype=np.uint8)
    encoded_ok, jpeg = cv2.imencode(".jpg", image)
    assert encoded_ok
    payload = base64.b64encode(jpeg.tobytes()).decode("ascii")

    with client.websocket_connect("/ws/monitoring") as websocket:
        status = websocket.receive_json()
        assert status["type"] == "status"
        websocket.send_json({"type": "frame", "image": "not-base64"})
        assert websocket.receive_json()["type"] == "error"
        websocket.send_json({
            "type": "frame", "camera_id": "integration-camera", "image": payload,
        })
        result = websocket.receive_json()
        assert result["type"] == "frame"
        frame = result["data"]
        assert frame["posture"]["status"] == "UNKNOWN"
        assert frame["posture"]["score"] is None
        assert frame["eye"]["eye_state"] == "UNKNOWN"
        assert frame["distance"]["status"] == "UNKNOWN"
        assert frame["multiple_faces"] is False
        assert frame["preview_jpeg"]

    stopped = client.post("/api/monitoring/stop")
    assert stopped.status_code == 200
