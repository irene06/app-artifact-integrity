import hashlib

import pytest
from fastapi.testclient import TestClient

from app.integrity import sha256_bytes, sha256_file, verify_sha256
from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client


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


def test_verify_sha256_returns_false_when_hashes_do_not_match():
    assert verify_sha256("abc123", "def456") is False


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


def test_hash_text_with_altered_text_returns_false(client):
    expected_sha256 = hashlib.sha256("texto original".encode("utf-8")).hexdigest()

    response = client.post(
        "/api/v1/hash/text",
        json={"text": "texto alterado", "expected_sha256": expected_sha256},
    )

    assert response.status_code == 200
    assert response.json()["verified"] is False


@pytest.mark.parametrize("payload", [{}, {"text": 123}])
def test_hash_text_rejects_invalid_or_incomplete_body(client, payload):
    response = client.post("/api/v1/hash/text", json=payload)

    assert response.status_code == 422
