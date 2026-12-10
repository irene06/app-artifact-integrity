from __future__ import annotations

import hashlib
import hmac
from pathlib import Path


def sha256_bytes(data: bytes) -> str:
    """Calcula el digest SHA-256 en hexadecimal para un bloque de bytes."""
    return hashlib.sha256(data).hexdigest()


def sha256_file(file_path: str | Path, chunk_size: int = 65536) -> dict[str, int | str]:
    """Calcula el hash SHA-256 por fragmentos usando un tamaño de bloque positivo.

    Raises:
        TypeError: Si ``chunk_size`` no es un entero.
        ValueError: Si ``chunk_size`` no es positivo.
    """
    if isinstance(chunk_size, bool) or not isinstance(chunk_size, int):
        raise TypeError("chunk_size debe ser un entero.")
    if chunk_size <= 0:
        raise ValueError("chunk_size debe ser un entero positivo.")

    path = Path(file_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Archivo no encontrado: {path}")

    hasher = hashlib.sha256()
    total_bytes = 0

    with path.open("rb") as fh:
        while chunk := fh.read(chunk_size):
            total_bytes += len(chunk)
            hasher.update(chunk)

    return {
        "file": str(path),
        "size_bytes": total_bytes,
        "sha256": hasher.hexdigest(),
    }


def verify_sha256(actual_hex: str, expected_hex: str) -> bool:
    """Compara dos hashes hexadecimales de forma constante para evitar timing leaks."""
    return hmac.compare_digest(actual_hex.strip().lower(), expected_hex.strip().lower())