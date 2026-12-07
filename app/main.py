from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from pydantic import BaseModel
from starlette.responses import FileResponse

from app.integrity import sha256_bytes, verify_sha256
from app.mcp_server import create_mcp_server

mcp = create_mcp_server()
mcp_app = mcp.http_app(path="/")

app = FastAPI(
    title="Artifact Integrity API + MCP",
    version="0.1.0",
    lifespan=mcp_app.lifespan,
)
INDEX_FILE = (Path(__file__).parent / "static" / "index.html").resolve()


class HashTextRequest(BaseModel):
    text: str
    expected_sha256: str | None = None


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(INDEX_FILE)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/v1/hash/text")
def hash_text(payload: HashTextRequest) -> dict[str, str | bool | None]:
    digest = sha256_bytes(payload.text.encode("utf-8"))
    matched = (
        verify_sha256(digest, payload.expected_sha256)
        if payload.expected_sha256 is not None
        else None
    )
    return {
        "sha256": digest,
        "verified": matched,
    }


app.mount("/mcp", mcp_app)