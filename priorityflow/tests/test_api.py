import os
import pytest
from fastapi.testclient import TestClient
from unittest.mock import patch, AsyncMock, MagicMock

# Set CONFIG_PATH before importing app
os.environ["CONFIG_PATH"] = os.path.join(
    os.path.dirname(__file__), "..", "config", "priority-config.yaml"
)


@pytest.fixture
def client(tmp_path):
    with patch("app.api.routes.get_db") as mock_get_db:
        # Mock DB session
        mock_session = AsyncMock()
        mock_session.add = MagicMock()
        mock_session.commit = AsyncMock()
        mock_session.execute = AsyncMock(
            return_value=MagicMock(scalar_one_or_none=MagicMock(return_value=None))
        )

        async def fake_get_db():
            yield mock_session

        mock_get_db.side_effect = fake_get_db

        from app.main import app
        with TestClient(app, raise_server_exceptions=False) as c:
            yield c


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_submit_task_returns_200(client):
    response = client.post(
        "/tasks",
        json={
            "payload": {"customer_tier": "PLATINUM", "amount": 250000},
            "metadata": {"client_id": "test"},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert "task_id" in data
    assert data["status"] in ("RUNNING", "QUEUED")
    assert data["executor"] in ("vip", "bulk", "main")
    assert "priority_path" in data
    assert "path_vector" in data


def test_submit_default_task(client):
    response = client.post(
        "/tasks",
        json={"payload": {"customer_tier": "BRONZE", "amount": 100}},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["priority_path"] == "DEFAULT"
    assert data["executor"] == "bulk"


def test_get_task_status(client):
    # Submit first
    submit_resp = client.post(
        "/tasks",
        json={"payload": {"customer_tier": "GOLD", "amount": 200000}},
    )
    assert submit_resp.status_code == 200
    task_id = submit_resp.json()["task_id"]

    # Get status
    status_resp = client.get(f"/tasks/{task_id}")
    assert status_resp.status_code == 200
    data = status_resp.json()
    assert data["task_id"] == task_id
    assert data["status"] in ("SUBMITTED", "QUEUED", "RUNNING", "COMPLETED", "FAILED")


def test_get_nonexistent_task(client):
    response = client.get("/tasks/nonexistent-task-id")
    assert response.status_code == 404


def test_get_stats(client):
    response = client.get("/stats")
    assert response.status_code == 200
    data = response.json()
    assert "executors" in data
    assert "overall" in data
    assert "vip" in data["executors"]
    assert "bulk" in data["executors"]
