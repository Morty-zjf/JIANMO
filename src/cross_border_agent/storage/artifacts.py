"""Filesystem-backed, content-addressed immutable artifact storage."""

from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from .hashing import content_hash, verify_content_hash

_SAFE_COMPONENT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_HASH = re.compile(r"^[0-9a-f]{64}$")


class ArtifactStoreError(RuntimeError):
    """Storage system error for an artifact operation."""


class ArtifactIntegrityError(ArtifactStoreError):
    """Raised when stored bytes or metadata do not match the reference."""

    code = "RESULT_INTEGRITY_ERROR"

    def __init__(self, message: str) -> None:
        super().__init__(f"{self.code}: {message}")


class ArtifactVersionError(ArtifactStoreError):
    """Raised when a caller asks for an incompatible metadata version."""

    code = "VERSION_MISMATCH"

    def __init__(self, message: str) -> None:
        super().__init__(f"{self.code}: {message}")


@dataclass(frozen=True)
class ArtifactRef:
    """Small, serializable reference; artifact content never enters State."""

    artifact_id: UUID
    artifact_type: str
    uri: str
    content_hash: str
    metadata_version: str
    byte_size: int
    created_at: datetime

    def to_dict(self) -> dict[str, str | int]:
        data = asdict(self)
        data["artifact_id"] = str(self.artifact_id)
        data["created_at"] = self.created_at.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: dict[str, str | int]) -> ArtifactRef:
        return cls(
            artifact_id=UUID(str(data["artifact_id"])),
            artifact_type=str(data["artifact_type"]),
            uri=str(data["uri"]),
            content_hash=str(data["content_hash"]),
            metadata_version=str(data["metadata_version"]),
            byte_size=int(data["byte_size"]),
            created_at=datetime.fromisoformat(str(data["created_at"])),
        )


class ArtifactStore:
    """Persist bytes atomically under a content-addressed local root."""

    def __init__(self, root: Path) -> None:
        self._root = Path(root).absolute()

    def write(self, content: bytes, *, artifact_type: str, metadata_version: str) -> ArtifactRef:
        """Store new bytes once, or return the same immutable reference."""
        self._validate_component(artifact_type, "artifact_type")
        self._validate_component(metadata_version, "metadata_version")
        digest = content_hash(content)
        uri = f"artifact://{artifact_type}/{metadata_version}/{digest}"
        path = self.resolve(uri)
        reference = ArtifactRef(
            artifact_id=uuid5(NAMESPACE_URL, uri),
            artifact_type=artifact_type,
            uri=uri,
            content_hash=digest,
            metadata_version=metadata_version,
            byte_size=len(content),
            created_at=datetime.now(timezone.utc),
        )

        if path.exists():
            return self._existing_reference(path, reference)

        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            created = self._atomic_create(path, content)
        except OSError as error:
            raise ArtifactStoreError(f"artifact write failed: {error}") from error

        if not created:
            return self._existing_reference(path, reference)
        try:
            self._write_metadata(path, reference)
        except OSError as error:
            raise ArtifactStoreError(f"artifact metadata write failed: {error}") from error
        return self._existing_reference(path, reference)

    def read(self, reference: ArtifactRef, *, metadata_version: str | None = None) -> bytes:
        """Load bytes only after their URI, version, metadata, and hash all verify."""
        if metadata_version is not None and metadata_version != reference.metadata_version:
            raise ArtifactVersionError("requested metadata version differs from artifact reference")
        path = self.resolve(reference.uri)
        try:
            content = path.read_bytes()
            stored_reference = ArtifactRef.from_dict(
                json.loads(self._metadata_path(path).read_text(encoding="utf-8"))
            )
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            raise ArtifactIntegrityError(f"artifact cannot be verified: {error}") from error
        if stored_reference != reference:
            raise ArtifactIntegrityError("artifact metadata differs from its reference")
        if not verify_content_hash(content, reference.content_hash):
            raise ArtifactIntegrityError("artifact content hash differs from its reference")
        return content

    def resolve(self, uri: str) -> Path:
        """Resolve a store URI without allowing paths outside the configured root."""
        match = re.fullmatch(r"artifact://([^/]+)/([^/]+)/([0-9a-f]{64})", uri)
        if match is None:
            raise ArtifactStoreError("invalid artifact reference")
        artifact_type, metadata_version, digest = match.groups()
        self._validate_component(artifact_type, "artifact_type")
        self._validate_component(metadata_version, "metadata_version")
        if not _HASH.fullmatch(digest):
            raise ArtifactStoreError("invalid content hash")
        path = self._root / artifact_type / metadata_version / f"{digest}.bin"
        try:
            path.relative_to(self._root)
        except ValueError:
            raise ArtifactStoreError("artifact path escapes store root")
        return path

    @staticmethod
    def _metadata_path(path: Path) -> Path:
        return path.with_suffix(".json")

    @staticmethod
    def _validate_component(value: str, name: str) -> None:
        if not _SAFE_COMPONENT.fullmatch(value):
            raise ArtifactStoreError(f"invalid {name}")

    def _existing_reference(self, path: Path, expected: ArtifactRef) -> ArtifactRef:
        try:
            content = path.read_bytes()
            if not verify_content_hash(content, expected.content_hash):
                raise ArtifactIntegrityError("existing artifact content hash differs from target")
            metadata_path = self._metadata_path(path)
            if not metadata_path.exists():
                self._write_metadata(path, expected)
                return self._existing_reference(path, expected)
            stored = ArtifactRef.from_dict(json.loads(metadata_path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            raise ArtifactIntegrityError(
                f"existing artifact cannot be verified: {error}"
            ) from error
        if (
            stored.artifact_id != expected.artifact_id
            or stored.artifact_type != expected.artifact_type
            or stored.uri != expected.uri
            or stored.content_hash != expected.content_hash
            or stored.metadata_version != expected.metadata_version
            or stored.byte_size != expected.byte_size
        ):
            raise ArtifactIntegrityError(
                "existing artifact metadata conflicts with immutable reference"
            )
        return stored

    @staticmethod
    def _atomic_create(path: Path, content: bytes) -> bool:
        handle, temporary_name = tempfile.mkstemp(
            dir=path.parent, prefix=".artifact-", suffix=".tmp"
        )
        temporary_path = Path(temporary_name)
        try:
            with os.fdopen(handle, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary_path, path)
            except FileExistsError:
                return False
            return True
        finally:
            temporary_path.unlink(missing_ok=True)

    @staticmethod
    def _write_metadata(path: Path, reference: ArtifactRef) -> None:
        metadata_path = ArtifactStore._metadata_path(path)
        if metadata_path.exists():
            return
        handle, temporary_name = tempfile.mkstemp(
            dir=path.parent, prefix=".metadata-", suffix=".tmp"
        )
        temporary_path = Path(temporary_name)
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump(reference.to_dict(), stream, sort_keys=True, separators=(",", ":"))
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary_path, metadata_path)
            except FileExistsError:
                return
        finally:
            temporary_path.unlink(missing_ok=True)
