from __future__ import annotations

from pathlib import Path
from fastmcp import FastMCP

from app.integrity import sha256_bytes, sha256_file, verify_sha256

BASE_DIR = Path("./artifacts").resolve()


def create_mcp_server() -> FastMCP:
    mcp = FastMCP("Artifact Integrity MCP")

    @mcp.tool
    def compute_text_sha256(text: str) -> dict[str, str]:
        """Calcula el hash SHA-256 UTF-8 de una cadena de texto."""
        return {"sha256": sha256_bytes(text.encode("utf-8"))}

    @mcp.tool
    def inspect_artifact_file(relative_path: str) -> dict[str, int | str]:
        """Calcula tamaño y SHA-256 de un archivo dentro del directorio de artefactos."""
        candidate = (BASE_DIR / relative_path).resolve()
        if BASE_DIR not in candidate.parents and candidate != BASE_DIR:
            raise ValueError("Ruta fuera del directorio permitido.")
        return sha256_file(candidate)

    @mcp.tool
    def check_hash_match(actual_sha256: str, expected_sha256: str) -> dict[str, bool]:
        """Verifica si un hash SHA-256 coincide con el valor esperado."""
        return {"matches": verify_sha256(actual_sha256, expected_sha256)}

    return mcp