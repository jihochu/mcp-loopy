import asyncio
import json
import re
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from fastapi import HTTPException
from .models import (
    ArtifactMeta,
    ParameterSpec,
    Pipeline,
    Run,
    RunError,
    RunResult,
    RunStatus,
)


class PipelineRegistry:
    def __init__(self):
        self.pipelines: Dict[str, Pipeline] = {}
        self._load_pipelines()

    def _load_pipelines(self):
        specs_dir = Path(__file__).parent / "pipeline_specs"
        if not specs_dir.exists() or not specs_dir.is_dir():
            return

        for filepath in specs_dir.glob("*.json"):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    pipeline = Pipeline.model_validate(data)
                    self.pipelines[pipeline.pipeline_id] = pipeline
            except Exception as e:
                print(f"Error loading pipeline from {filepath}: {e}")

    def list_pipelines(self) -> List[Pipeline]:
        return list(self.pipelines.values())

    def get_pipeline(self, pipeline_id: str) -> Optional[Pipeline]:
        return self.pipelines.get(pipeline_id)


def validate_params(specs: List[ParameterSpec], params: Dict[str, Any]) -> None:
    # Check for required params
    for spec in specs:
        if spec.required and spec.name not in params:
            raise HTTPException(
                status_code=400, detail=f"Missing required parameter: {spec.name}"
            )

    for key, value in params.items():
        spec = next((s for s in specs if s.name == key), None)
        if not spec:
            raise HTTPException(status_code=400, detail=f"Unknown parameter: {key}")

        # Basic exact type checking
        numeric_value: Optional[float] = None
        string_value: Optional[str] = None

        if spec.type == "string":
            if not isinstance(value, str):
                raise HTTPException(
                    status_code=400, detail=f"Parameter {key} must be a string"
                )
            string_value = value
        elif spec.type == "int":
            if not isinstance(value, int):
                raise HTTPException(
                    status_code=400, detail=f"Parameter {key} must be an integer"
                )
            numeric_value = float(value)
        elif spec.type == "float":
            if not isinstance(value, (int, float)):
                raise HTTPException(
                    status_code=400, detail=f"Parameter {key} must be a float"
                )
            numeric_value = float(value)
        elif spec.type == "bool":
            if not isinstance(value, bool):
                raise HTTPException(
                    status_code=400, detail=f"Parameter {key} must be a boolean"
                )

        # Check constraints
        if spec.constraints:
            if (
                spec.constraints.enum_values
                and value not in spec.constraints.enum_values
            ):
                raise HTTPException(
                    status_code=400,
                    detail=f"Parameter {key} must be one of {spec.constraints.enum_values}",
                )
            if (
                spec.constraints.min is not None
                and numeric_value is not None
                and numeric_value < spec.constraints.min
            ):
                raise HTTPException(
                    status_code=400,
                    detail=f"Parameter {key} must be >= {spec.constraints.min}",
                )
            if (
                spec.constraints.max is not None
                and numeric_value is not None
                and numeric_value > spec.constraints.max
            ):
                raise HTTPException(
                    status_code=400,
                    detail=f"Parameter {key} must be <= {spec.constraints.max}",
                )
            if spec.constraints.regex and string_value is not None:
                if not re.match(spec.constraints.regex, string_value):
                    raise HTTPException(
                        status_code=400,
                        detail=f"Parameter {key} does not match required format",
                    )


def create_run(pipeline_id: str, params: Dict[str, Any]) -> Run:
    pipeline = pipeline_registry.get_pipeline(pipeline_id)
    if not pipeline:
        raise HTTPException(status_code=404, detail="Pipeline not found")

    validate_params(pipeline.parameters, params)
    return run_manager.create_run(pipeline_id, params)


def get_run(run_id: UUID) -> Run:
    run = run_manager.get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")
    return run


class RunManager:
    def __init__(self):
        self.runs: Dict[UUID, Run] = {}

    def create_run(self, pipeline_id: str, params: Dict[str, Any]) -> Run:
        now = datetime.now(timezone.utc)
        run_id = uuid4()
        run = Run(
            run_id=run_id,
            pipeline_id=pipeline_id,
            params=params,
            status=RunStatus.QUEUED,
            progress=0.0,
            created_at=now,
            updated_at=now,
        )
        self.runs[run_id] = run
        return run

    def get_run(self, run_id: UUID) -> Optional[Run]:
        return self.runs.get(run_id)

    async def execute_run_async(self, run_id: UUID):
        run = self.runs.get(run_id)
        if not run:
            return

        run.status = RunStatus.RUNNING
        run.updated_at = datetime.now(timezone.utc)

        try:
            # Simulate work
            for i in range(1, 6):
                await asyncio.sleep(1)
                run.progress = i * 0.2
                run.updated_at = datetime.now(timezone.utc)

            # Success
            run.status = RunStatus.SUCCEEDED
            run.progress = 1.0
            run.updated_at = datetime.now(timezone.utc)
            run.result = RunResult(
                artifacts=[
                    ArtifactMeta(
                        name="output.zip",
                        type="application/zip",
                        download_url=f"https://placeholder-storage.local/download/{run_id}/output.zip",
                        size_bytes=1024 * 1024 * 5,
                    )
                ]
            )

        except Exception as e:
            run.status = RunStatus.FAILED
            run.error = RunError(code="INTERNAL_ERROR", message=str(e))
            run.updated_at = datetime.now(timezone.utc)


class ArtifactService:
    def __init__(self, run_manager: RunManager):
        self.run_manager = run_manager

    def list_artifacts(self, run_id: UUID) -> List[ArtifactMeta]:
        run = self.run_manager.get_run(run_id)
        if not run:
            raise HTTPException(status_code=404, detail="Run not found")
        if run.status != RunStatus.SUCCEEDED or not run.result:
            return []
        return run.result.artifacts


# Instantiate singletons
pipeline_registry = PipelineRegistry()
run_manager = RunManager()
artifact_service = ArtifactService(run_manager)
