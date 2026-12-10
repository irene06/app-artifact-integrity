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


def validate_sha256_hex(value: str) -> None:
    """Valida que un valor sea un SHA-256 hexadecimal de 64 caracteres."""
    if (
        not isinstance(value, str)
        or len(value) != 64
        or any(character not in "0123456789abcdefABCDEF" for character in value)
    ):
        raise ValueError(
            "El hash SHA-256 debe contener exactamente 64 caracteres hexadecimales."
        )


def verify_sha256(actual_hex: str, expected_hex: str) -> bool:
    """Valida y compara hashes SHA-256 hexadecimales de forma constante."""
    validate_sha256_hex(actual_hex)
    validate_sha256_hex(expected_hex)
    return hmac.compare_digest(actual_hex.lower(), expected_hex.lower())