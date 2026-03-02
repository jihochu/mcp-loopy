import asyncio
import json
from uuid import UUID
from typing import Dict, Any

from fastapi import HTTPException
from mcp.server.fastmcp import FastMCP

from .services import (
    artifact_service,
    create_run,
    get_run,
    pipeline_registry,
    run_manager,
)

mcp = FastMCP("mcp-loopy")
mcp.settings.streamable_http_path = "/mcp"


def _json_ok(data: Any) -> str:
    return json.dumps({"ok": True, "data": data}, indent=2)


def _json_error(code: str, message: str, status_code: int | None = None) -> str:
    payload: Dict[str, Any] = {
        "ok": False,
        "error": {
            "code": code,
            "message": message,
        },
    }
    if status_code is not None:
        payload["error"]["status_code"] = status_code
    return json.dumps(payload, indent=2)


# ==========================================
# Tools
# ==========================================


@mcp.tool(name="runs.create")
async def runs_create(pipeline_id: str, params: Dict[str, Any]) -> str:
    """
    Create a new pipeline execution run.
    """
    try:
        run = create_run(pipeline_id, params)
        asyncio.create_task(run_manager.execute_run_async(run.run_id))
        return _json_ok(run.model_dump(mode="json"))
    except HTTPException as e:
        return _json_error("HTTP_ERROR", str(e.detail), status_code=e.status_code)
    except Exception as e:
        return _json_error("INTERNAL_ERROR", str(e))


@mcp.tool(name="runs.get")
async def runs_get(run_id: str) -> str:
    """
    Check the status of a specific run.
    """
    try:
        uid = UUID(run_id)
        run = get_run(uid)
        return _json_ok(run.model_dump(mode="json"))
    except ValueError:
        return _json_error("INVALID_RUN_ID", "Invalid Run ID format.", status_code=400)
    except HTTPException as e:
        return _json_error("HTTP_ERROR", str(e.detail), status_code=e.status_code)
    except Exception as e:
        return _json_error("INTERNAL_ERROR", str(e))


@mcp.tool(name="runs.artifacts")
async def runs_artifacts(run_id: str) -> str:
    """
    Retrieve artifacts for a completed run.
    """
    try:
        uid = UUID(run_id)
        artifacts = artifact_service.list_artifacts(uid)
        return _json_ok(
            {
                "run_id": run_id,
                "artifacts": [a.model_dump(mode="json") for a in artifacts],
            }
        )
    except ValueError:
        return _json_error("INVALID_RUN_ID", "Invalid Run ID format.", status_code=400)
    except HTTPException as e:
        return _json_error("HTTP_ERROR", str(e.detail), status_code=e.status_code)
    except Exception as e:
        return _json_error("INTERNAL_ERROR", str(e))


# ==========================================
# Resources
# ==========================================


@mcp.resource("mcp://loopy/pipelines")
def list_pipelines() -> str:
    """List all available pipelines."""
    pipelines = pipeline_registry.list_pipelines()
    return _json_ok([p.model_dump(mode="json") for p in pipelines])


@mcp.resource("mcp://loopy/runs/{run_id}/result")
def get_run_result(run_id: str) -> str:
    """
    Get the result of a specific pipeline run.
    """
    try:
        uid = UUID(run_id)
        run = get_run(uid)
        if run.status != "SUCCEEDED":
            return _json_error(
                "RUN_NOT_READY",
                f"Run {run_id} is currently {run.status}. Result not available yet.",
                status_code=409,
            )

        if not run.result:
            return _json_error(
                "RESULT_NOT_FOUND",
                "Run succeeded but no result data found.",
                status_code=404,
            )

        return _json_ok(run.result.model_dump(mode="json"))
    except ValueError:
        return _json_error("INVALID_RUN_ID", "Invalid Run ID format.", status_code=400)
    except HTTPException as e:
        return _json_error("HTTP_ERROR", str(e.detail), status_code=e.status_code)


@mcp.resource("mcp://loopy/runs/{run_id}/artifact")
def download_artifact(run_id: str) -> str:
    """
    Simulate downloading artifacts by outputting their metadata and download URLs.
    """
    try:
        uid = UUID(run_id)
        artifacts = artifact_service.list_artifacts(uid)
        download_info = [
            f"Artifact: {a.name}\nType: {a.type}\nSize: {a.size_bytes} bytes\nURL: {a.download_url}"
            for a in artifacts
        ]
        return _json_ok({"run_id": run_id, "downloads": download_info})
    except ValueError:
        return _json_error("INVALID_RUN_ID", "Invalid Run ID format.", status_code=400)
    except HTTPException as e:
        return _json_error("HTTP_ERROR", str(e.detail), status_code=e.status_code)


# ==========================================
# Prompts
# ==========================================


@mcp.prompt(name="analyze_pipeline_result")
def analyze_pipeline_result(run_id: str) -> str:
    """
    Generate a prompt to analyze the results of a specific pipeline run.
    """
    return f"""Please analyze the pipeline run results for run ID: {run_id}
1. Review the generated artifacts and outputs.
2. Check for any anomalies or warnings.
3. Summarize the key findings from this execution.

To do this, use the 'runs.get' and 'runs.artifacts' tools or fetch the 'mcp://loopy/runs/{run_id}/result' resource.
"""


@mcp.prompt(name="summarize_training_metrics")
def summarize_training_metrics(run_id: str) -> str:
    """
    Generate a prompt to summarize MLOps training metrics.
    """
    return f"""Please summarize the training metrics for the pipeline run ID: {run_id}.
    
Focus on:
1. Loss reduction over time.
2. Final validation accuracy.
3. Resource utilization (if monitoring data is present in artifacts).

You can use 'runs.artifacts' to find the training metric logs for this run.
"""
