from enum import Enum
from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field
from datetime import datetime
from uuid import UUID

class RunStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"

class ParameterConstraint(BaseModel):
    enum_values: Optional[List[str]] = None
    min: Optional[float] = None
    max: Optional[float] = None
    regex: Optional[str] = None

class ParameterSpec(BaseModel):
    name: str
    type: str # string|int|float|bool|enum|object|array|file|json
    required: bool
    default: Optional[Any] = None
    description: str
    constraints: Optional[ParameterConstraint] = None
    example: Optional[Any] = None

class Pipeline(BaseModel):
    pipeline_id: str
    name: str
    description: str
    version: str
    parameters: List[ParameterSpec]

class RunError(BaseModel):
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None

class ArtifactMeta(BaseModel):
    name: str
    type: str
    size_bytes: Optional[int] = None
    sha256: Optional[str] = None
    download_url: str
    expires_at: Optional[datetime] = None

class RunResult(BaseModel):
    artifacts: List[ArtifactMeta]

class Run(BaseModel):
    run_id: UUID
    pipeline_id: str
    user_id: Optional[str] = None
    params: Dict[str, Any]
    status: RunStatus
    progress: Optional[float] = None
    created_at: datetime
    updated_at: datetime
    error: Optional[RunError] = None
    result: Optional[RunResult] = None

# ---- Response Models ----

class PipelineListResponse(BaseModel):
    pipelines: List[Pipeline]

class CreateRunRequest(BaseModel):
    pipeline_id: str
    params: Dict[str, Any]

class CreateRunResponse(BaseModel):
    run_id: UUID
    status_url: str

class ArtifactListResponse(BaseModel):
    run_id: UUID
    artifacts: List[ArtifactMeta]
