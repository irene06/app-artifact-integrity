from __future__ import annotations

import os
from pathlib import Path

from fastmcp import FastMCP

from app.integrity import sha256_bytes, sha256_file, verify_sha256

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ARTIFACTS_DIR = PROJECT_ROOT / "artifacts"


def resolve_artifacts_dir(configured_path: str | None = None) -> Path:
    """Resuelve ARTIFACTS_DIR o usa la carpeta artifacts del proyecto."""
    value = configured_path
    if value is None:
        value = os.environ.get("ARTIFACTS_DIR")
    if value is None:
        return DEFAULT_ARTIFACTS_DIR.resolve()
    if not value.strip():
        raise ValueError("ARTIFACTS_DIR no puede estar vacío.")

    path = Path(value).expanduser()
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    return path.resolve()


ARTIFACTS_DIR = resolve_artifacts_dir()


def create_mcp_server() -> FastMCP:
    mcp = FastMCP("Artifact Integrity MCP")

    @mcp.tool
    def compute_text_sha256(text: str) -> dict[str, str]:
        """Calcula el hash SHA-256 UTF-8 de una cadena de texto."""
        return {"sha256": sha256_bytes(text.encode("utf-8"))}

    @mcp.tool
    def inspect_artifact_file(relative_path: str) -> dict[str, int | str]:
        """Calcula tamaño y SHA-256 de un archivo dentro de ARTIFACTS_DIR."""
        candidate = (ARTIFACTS_DIR / relative_path).resolve()
        if ARTIFACTS_DIR not in candidate.parents and candidate != ARTIFACTS_DIR:
            raise ValueError("Ruta fuera del directorio permitido.")
        return sha256_file(candidate)

    @mcp.tool
    def check_hash_match(actual_sha256: str, expected_sha256: str) -> dict[str, bool]:
        """Verifica hashes SHA-256 hexadecimales válidos de 64 caracteres."""
        return {"matches": verify_sha256(actual_sha256, expected_sha256)}

    return mcp