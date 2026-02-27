import asyncio
import json
from uuid import UUID
from typing import Dict, Any

from pydantic import BaseModel, create_model, Field
from mcp.server.fastmcp import FastMCP, Context
from mcp.types import TextContent

from .services import pipeline_registry, run_manager, artifact_service

mcp = FastMCP("mcp-loopy-runner")
mcp.settings.streamable_http_path = "/mcp"

# ==========================================
# Tools
# ==========================================

@mcp.tool(name="runs.create")
async def runs_create(pipeline_id: str, params: Dict[str, Any]) -> str:
    """
    Create a new pipeline execution run.
    """
    try:
        run = run_manager.create_run(pipeline_id, params)
        asyncio.create_task(run_manager.execute_run_async(run.run_id))
        return f"Successfully created run {run.run_id} for pipeline {pipeline_id}."
    except Exception as e:
        return f"Error creating run: {e}"

@mcp.tool(name="runs.get")
async def runs_get(run_id: str) -> str:
    """
    Check the status of a specific run.
    """
    try:
        uid = UUID(run_id)
        run = run_manager.get_run(uid)
        if not run:
            return f"Run {run_id} not found."
        return run.model_dump_json(indent=2)
    except ValueError:
        return "Invalid Run ID format."
    except Exception as e:
        return f"Error retrieving run: {e}"

@mcp.tool(name="runs.artifacts")
async def runs_artifacts(run_id: str) -> str:
    """
    Retrieve artifacts for a completed run.
    """
    try:
        uid = UUID(run_id)
        artifacts = artifact_service.list_artifacts(uid)
        if not artifacts:
            return f"No artifacts available for run {run_id}. The run might not be completed or simply produced no artifacts."
        return json.dumps([a.model_dump() for a in artifacts], indent=2)
    except ValueError:
        return "Invalid Run ID format."
    except Exception as e:
        return f"Error retrieving artifacts: {e}"


# ==========================================
# Resources
# ==========================================

@mcp.resource("pipeline://list")
def list_pipelines() -> str:
    """List all available pipelines."""
    pipelines = pipeline_registry.list_pipelines()
    return json.dumps([p.model_dump() for p in pipelines], indent=2)

@mcp.resource("run://{run_id}/result")
def get_run_result(run_id: str) -> str:
    """
    Get the result of a specific pipeline run.
    """
    try:
        uid = UUID(run_id)
        run = run_manager.get_run(uid)
        if not run:
            return f"Error: Run {run_id} not found."
        if run.status != "SUCCEEDED":
            return f"Run {run_id} is currently {run.status}. Result not available yet."
        
        if not run.result:
            return "Run succeeded but no result data found."
            
        return run.result.model_dump_json(indent=2)
    except ValueError:
        return "Invalid Run ID format."

@mcp.resource("artifact://download/{run_id}")
def download_artifact(run_id: str) -> str:
    """
    Simulate downloading artifacts by outputting their metadata and download URLs.
    """
    try:
        uid = UUID(run_id)
        artifacts = artifact_service.list_artifacts(uid)
        if not artifacts:
            return f"No artifacts available to download for run {run_id}."
        
        download_info = [
            f"Artifact: {a.name}\nType: {a.type}\nSize: {a.size_bytes} bytes\nURL: {a.download_url}"
            for a in artifacts
        ]
        return "\n\n".join(download_info)
    except ValueError:
        return "Invalid Run ID format."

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

To do this, use the 'runs.get' and 'runs.artifacts' tools or fetch the 'run://{run_id}/result' resource.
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
