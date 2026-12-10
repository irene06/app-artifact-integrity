import asyncio
import hashlib
import os
import subprocess
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastmcp import Client
from fastmcp.exceptions import ToolError
from fastapi.testclient import TestClient

from app import mcp_server
from app.integrity import sha256_bytes, sha256_file, verify_sha256
from app.main import app
from app.mcp_server import create_mcp_server
from app.security import MAX_REQUEST_BODY_BYTES, RequestProtectionMiddleware


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


def call_mcp_tool(name, arguments):
    async def invoke():
        async with Client(create_mcp_server()) as mcp_client:
            return await mcp_client.call_tool(name, arguments)

    return asyncio.run(invoke())


def test_sha256_bytes_calculates_utf8_text_with_accents_and_newlines():
    text = "canción: mañana\nlínea dos\n"

    assert sha256_bytes(text.encode("utf-8")) == hashlib.sha256(
        text.encode("utf-8")
    ).hexdigest()


def test_sha256_bytes_calculates_empty_text():
    assert sha256_bytes(b"") == hashlib.sha256(b"").hexdigest()


def test_sha256_file_calculates_hash_using_positive_chunk_size(tmp_path):
    content = b"artifact integrity"
    file_path = tmp_path / "artifact.bin"
    file_path.write_bytes(content)

    result = sha256_file(file_path, chunk_size=4)

    assert result["size_bytes"] == len(content)
    assert result["sha256"] == hashlib.sha256(content).hexdigest()


@pytest.mark.parametrize("chunk_size", [0, -1])
def test_sha256_file_rejects_non_positive_chunk_size(tmp_path, chunk_size):
    file_path = tmp_path / "artifact.bin"
    file_path.write_bytes(b"content")

    with pytest.raises(ValueError, match="chunk_size debe ser un entero positivo"):
        sha256_file(file_path, chunk_size=chunk_size)


@pytest.mark.parametrize("chunk_size", [True, 1.5, "2"])
def test_sha256_file_rejects_non_integer_chunk_size(tmp_path, chunk_size):
    file_path = tmp_path / "artifact.bin"
    file_path.write_bytes(b"content")

    with pytest.raises(TypeError, match="chunk_size debe ser un entero"):
        sha256_file(file_path, chunk_size=chunk_size)


def test_verify_sha256_returns_true_when_hashes_match():
    digest = sha256_bytes("prueba".encode("utf-8"))

    assert verify_sha256(digest, digest) is True


def test_verify_sha256_accepts_uppercase_hex():
    assert verify_sha256("A" * 64, "a" * 64) is True


def test_verify_sha256_returns_false_when_hashes_do_not_match():
    assert verify_sha256("a" * 64, "b" * 64) is False


@pytest.mark.parametrize(
    ("actual_sha256", "expected_sha256"),
    [
        ("not-a-hash", "0" * 64),
        ("0" * 64, "not-a-hash"),
        ("0" * 63, "0" * 64),
        ("g" * 64, "0" * 64),
        ("0" * 64 + " ", "0" * 64),
    ],
)
def test_verify_sha256_rejects_malformed_hashes(actual_sha256, expected_sha256):
    with pytest.raises(ValueError, match="64 caracteres hexadecimales"):
        verify_sha256(actual_sha256, expected_sha256)


def test_health_returns_ok(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_hash_text_without_expected_hash_returns_null_verification(client):
    response = client.post("/api/v1/hash/text", json={"text": "hola"})

    assert response.status_code == 200
    assert response.json() == {
        "sha256": hashlib.sha256("hola".encode("utf-8")).hexdigest(),
        "verified": None,
    }


def test_hash_text_with_matching_expected_hash_returns_true(client):
    text = "prueba-mcp"
    expected_sha256 = hashlib.sha256(text.encode("utf-8")).hexdigest()

    response = client.post(
        "/api/v1/hash/text",
        json={"text": text, "expected_sha256": expected_sha256},
    )

    assert response.status_code == 200
    assert response.json() == {"sha256": expected_sha256, "verified": True}


@pytest.mark.parametrize(
    "expected_sha256",
    ["not-a-hash", "0" * 63, "g" * 64, "0" * 64 + " "],
)
def test_hash_text_rejects_malformed_expected_hash(client, expected_sha256):
    response = client.post(
        "/api/v1/hash/text",
        json={"text": "hola", "expected_sha256": expected_sha256},
    )

    assert response.status_code == 422
    assert "64 caracteres hexadecimales" in response.text


def test_hash_text_with_altered_text_returns_false(client):
    expected_sha256 = hashlib.sha256("texto original".encode("utf-8")).hexdigest()

    response = client.post(
        "/api/v1/hash/text",
        json={"text": "texto alterado", "expected_sha256": expected_sha256},
    )

    assert response.status_code == 200
    assert response.json()["verified"] is False


@pytest.mark.parametrize(
    ("actual_sha256", "expected_sha256"),
    [
        ("not-a-hash", "0" * 64),
        ("0" * 64, "not-a-hash"),
    ],
)
def test_mcp_check_hash_match_rejects_malformed_hashes(
    actual_sha256, expected_sha256
):
    with pytest.raises(ToolError, match="64 caracteres hexadecimales"):
        call_mcp_tool(
            "check_hash_match",
            {
                "actual_sha256": actual_sha256,
                "expected_sha256": expected_sha256,
            },
        )


def test_artifacts_root_is_configurable_and_has_stable_default(
    monkeypatch, tmp_path
):
    configured_root = tmp_path / "custom-artifacts"
    monkeypatch.setenv("ARTIFACTS_DIR", str(configured_root))
    assert mcp_server.resolve_artifacts_dir() == configured_root.resolve()

    monkeypatch.setenv("ARTIFACTS_DIR", "relative-artifacts")
    assert mcp_server.resolve_artifacts_dir() == (
        mcp_server.PROJECT_ROOT / "relative-artifacts"
    ).resolve()

    monkeypatch.delenv("ARTIFACTS_DIR")
    assert mcp_server.resolve_artifacts_dir() == (
        mcp_server.PROJECT_ROOT / "artifacts"
    ).resolve()


def test_inspect_artifact_file_returns_metadata_for_file_inside_root(
    monkeypatch, tmp_path
):
    root = tmp_path / "artifacts"
    root.mkdir()
    file_path = root / "sample.bin"
    content = b"artifact contents"
    file_path.write_bytes(content)
    monkeypatch.setattr(mcp_server, "ARTIFACTS_DIR", root.resolve())

    result = call_mcp_tool(
        "inspect_artifact_file",
        {"relative_path": "sample.bin"},
    )

    assert result.structured_content == {
        "file": str(file_path.resolve()),
        "size_bytes": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
    }


def test_inspect_artifact_file_rejects_missing_file(monkeypatch, tmp_path):
    root = tmp_path / "artifacts"
    root.mkdir()
    monkeypatch.setattr(mcp_server, "ARTIFACTS_DIR", root.resolve())

    with pytest.raises(ToolError, match="Archivo no encontrado"):
        call_mcp_tool(
            "inspect_artifact_file",
            {"relative_path": "missing.bin"},
        )


def test_inspect_artifact_file_rejects_path_traversal(monkeypatch, tmp_path):
    root = tmp_path / "artifacts"
    root.mkdir()
    monkeypatch.setattr(mcp_server, "ARTIFACTS_DIR", root.resolve())

    with pytest.raises(ToolError, match="Ruta fuera del directorio permitido"):
        call_mcp_tool(
            "inspect_artifact_file",
            {"relative_path": "..\\outside.bin"},
        )


def test_inspect_artifact_file_rejects_symlink_outside_root(
    monkeypatch, tmp_path
):
    root = tmp_path / "artifacts"
    root.mkdir()
    outside_dir = tmp_path / "outside"
    outside_dir.mkdir()
    outside_file = outside_dir / "outside.bin"
    outside_file.write_bytes(b"outside")
    link = root / "outside-link"

    try:
        link.symlink_to(outside_dir, target_is_directory=True)
    except (NotImplementedError, OSError):
        try:
            result = subprocess.run(
                [
                    os.environ.get("COMSPEC", "cmd.exe"),
                    "/c",
                    "mklink",
                    "/J",
                    str(link),
                    str(outside_dir),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
        except OSError as junction_error:
            pytest.skip(
                f"El sistema no permite crear symlinks ni junctions: {junction_error}"
            )
        if result.returncode != 0:
            pytest.skip(
                f"No se pudo crear una junction para la prueba: {result.stderr}"
            )

    monkeypatch.setattr(mcp_server, "ARTIFACTS_DIR", root.resolve())

    try:
        with pytest.raises(ToolError, match="Ruta fuera del directorio permitido"):
            call_mcp_tool(
                "inspect_artifact_file",
                {"relative_path": "outside-link\\outside.bin"},
            )
    finally:
        if link.exists() or link.is_symlink():
            link.rmdir()


@pytest.mark.parametrize("payload", [{}, {"text": 123}])
def test_hash_text_rejects_invalid_or_incomplete_body(client, payload):
    response = client.post("/api/v1/hash/text", json=payload)

    assert response.status_code == 422


@pytest.mark.parametrize("path", ["/api/v1/hash/text", "/mcp/"])
def test_request_body_size_limit_returns_413(client, path):
    response = client.post(path, content=b"x" * (MAX_REQUEST_BODY_BYTES + 1))

    assert response.status_code == 413
    assert response.json()["detail"] == (
        f"El cuerpo de la solicitud supera el límite de {MAX_REQUEST_BODY_BYTES} bytes."
    )


@pytest.mark.parametrize("path", ["/api/v1/hash/text", "/mcp/"])
def test_rate_limit_returns_429_after_configured_requests(path):
    test_app = FastAPI()
    test_app.add_api_route(path, lambda: {"status": "ok"}, methods=["POST"])
    test_app.add_middleware(
        RequestProtectionMiddleware,
        rate_limit_requests=2,
        rate_limit_window_seconds=60,
    )

    with TestClient(test_app) as test_client:
        assert test_client.post(path).status_code == 200
        assert test_client.post(path).status_code == 200
        response = test_client.post(path)

    assert response.status_code == 429
    assert int(response.headers["retry-after"]) > 0


def test_request_body_size_limit_checks_streamed_body_without_content_length():
    unused_app = AsyncMock()
    middleware = RequestProtectionMiddleware(
        app=unused_app,
        max_request_body_bytes=8,
    )
    messages = [
        {"type": "http.request", "body": b"12345678", "more_body": True},
        {"type": "http.request", "body": b"9", "more_body": False},
    ]
    responses = []

    async def receive():
        return messages.pop(0)

    async def send(message):
        responses.append(message)

    asyncio.run(
        middleware(
            {
                "type": "http",
                "method": "POST",
                "path": "/health",
                "headers": [],
                "client": ("127.0.0.1", 1234),
            },
            receive,
            send,
        )
    )

    unused_app.assert_not_awaited()
    assert responses[0]["status"] == 413
