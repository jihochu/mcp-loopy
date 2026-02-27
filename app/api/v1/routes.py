from typing import Any, Dict
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException
from ...models import (
    ArtifactListResponse,
    CreateRunRequest,
    CreateRunResponse,
    Pipeline,
    PipelineListResponse,
    Run,
)
from ...services import (
    artifact_service,
    pipeline_registry,
    run_manager,
    validate_params,
)

router = APIRouter()

@router.get("/pipelines", response_model=PipelineListResponse)
def list_pipelines():
    """6.1 List Pipelines"""
    return PipelineListResponse(pipelines=pipeline_registry.list_pipelines())

@router.get("/pipelines/{pipeline_id}", response_model=Pipeline)
def get_pipeline_detail(pipeline_id: str):
    """6.2 Get Pipeline Detail + ParameterSpec"""
    pipeline = pipeline_registry.get_pipeline(pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return pipeline

@router.post("/runs", response_model=CreateRunResponse, status_code=201)
def create_run(request: CreateRunRequest, background_tasks: BackgroundTasks):
    """6.3 Create Run (Async)"""
    pipeline = pipeline_registry.get_pipeline(request.pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")
    
    # Validation Rules (Contract)
    validate_params(pipeline.parameters, request.params)

    # Create run
    run = run_manager.create_run(request.pipeline_id, request.params)

    # Start async execution
    background_tasks.add_task(run_manager.execute_run_async, run.run_id)

    return CreateRunResponse(
        run_id=run.run_id,
        status_url=f"/v1/runs/{run.run_id}"
    )

@router.get("/runs/{run_id}", response_model=Run)
def get_run_status(run_id: UUID):
    """6.4 Get Run Status"""
    run = run_manager.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run

@router.get("/runs/{run_id}/artifacts", response_model=ArtifactListResponse)
def list_artifacts(run_id: UUID):
    """6.5 List Artifacts + Download Links"""
    run = run_manager.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
        
    artifacts = artifact_service.list_artifacts(run_id)
    return ArtifactListResponse(run_id=run_id, artifacts=artifacts)
