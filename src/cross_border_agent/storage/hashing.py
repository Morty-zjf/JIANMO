"""Deterministic content hashing for immutable local artifacts."""

from __future__ import annotations

from hashlib import sha256


def content_hash(content: bytes) -> str:
    """Return the SHA-256 digest for exact artifact bytes."""
    return sha256(content).hexdigest()


def verify_content_hash(content: bytes, expected_hash: str) -> bool:
    """Check whether exact artifact bytes match their recorded digest."""
    return content_hash(content) == expected_hash
