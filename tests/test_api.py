import asyncio
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_list_pipelines():
    response = client.get("/v1/pipelines")
    assert response.status_code == 200
    data = response.json()
    assert "pipelines" in data
    assert len(data["pipelines"]) > 0
    assert data["pipelines"][0]["pipeline_id"] == "demo-pipeline"

def test_get_pipeline_detail():
    response = client.get("/v1/pipelines/demo-pipeline")
    assert response.status_code == 200
    data = response.json()
    assert data["pipeline_id"] == "demo-pipeline"
    assert "parameters" in data
    assert len(data["parameters"]) > 0

def test_create_run_validation_error():
    # Missing required param 'input_path'
    response = client.post("/v1/runs", json={
        "pipeline_id": "demo-pipeline",
        "params": {
            "mode": "fast"
        }
    })
    assert response.status_code == 400

    # Invalid enum value for 'mode'
    response = client.post("/v1/runs", json={
        "pipeline_id": "demo-pipeline",
        "params": {
            "input_path": "/data/in.csv",
            "mode": "superfast"
        }
    })
    assert response.status_code == 400

def test_create_and_get_run():
    # Valid Request
    response = client.post("/v1/runs", json={
        "pipeline_id": "demo-pipeline",
        "params": {
            "input_path": "/data/in.csv",
            "mode": "fast",
            "batch_size": 500
        }
    })
    assert response.status_code == 201
    data = response.json()
    assert "run_id" in data
    assert "status_url" in data
    run_id = data["run_id"]

    # Get Status initially
    # TestClient runs BackgroundTasks synchronously, so it will already be SUCCEEDED.
    response = client.get(f"/v1/runs/{run_id}")
    assert response.status_code == 200
    assert response.json()["status"] == "SUCCEEDED"

    # Get Status a bit later (RUNNING or SUCCEEDED)
    # Using TestClient doesn't directly run background tasks asynchronously in the same way,
    # but Starlette / FastAPI TestClient *does* run background tasks inline after the response is sent.
    
    # Let's check the status after background tasks run
    response = client.get(f"/v1/runs/{run_id}")
    assert response.status_code == 200
    # Because TestClient runs background tasks before returning the POST, it actually finishes
    # let's verify if it's SUCCEEDED
    assert response.json()["status"] == "SUCCEEDED"
    assert response.json()["progress"] == 1.0

    # Get Artifacts
    response = client.get(f"/v1/runs/{run_id}/artifacts")
    assert response.status_code == 200
    artifacts_data = response.json()
    assert artifacts_data["run_id"] == run_id
    assert len(artifacts_data["artifacts"]) == 1
    assert artifacts_data["artifacts"][0]["download_url"].startswith("https://")
