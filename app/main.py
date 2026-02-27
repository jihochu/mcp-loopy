from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import os
import uvicorn
from .api.v1.routes import router as v1_router
from .mcp_server import mcp

# Initialize the StreamableHTTP application to eagerly create the session manager
mcp_app = mcp.streamable_http_app()


@asynccontextmanager
async def app_lifespan(app: FastAPI):
    # The session_manager.run() is an asynccontextmanager required for StreamableHTTP lifecycle
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="MCP Loopy Runner tool",
    description="HTTP-based MCP Tool for asynchronous pipeline execution.",
    version="0.1.0",
    lifespan=app_lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["mcp-session-id"],
)

app.include_router(v1_router, prefix="/v1")

# Add FastMCP routes directly to avoid mounting/redirect issues
app.router.routes.extend(mcp_app.routes)


@app.get("/health")
def health_check():
    return {"status": "ok"}


def run() -> None:
    host = os.getenv("LOOPY_HOST", "127.0.0.1")
    port = int(os.getenv("LOOPY_PORT", "8000"))
    uvicorn.run("app.main:app", host=host, port=port)
