from concurrent.futures import ThreadPoolExecutor

import pytest

from cross_border_agent.storage.artifacts import (
    ArtifactIntegrityError,
    ArtifactStore,
    ArtifactStoreError,
    ArtifactVersionError,
)
from cross_border_agent.storage.hashing import content_hash


def test_same_content_is_idempotent_and_changed_content_gets_a_new_reference(tmp_path) -> None:
    store = ArtifactStore(tmp_path)

    first = store.write(b"first", artifact_type="raw_data", metadata_version="v1")
    repeated = store.write(b"first", artifact_type="raw_data", metadata_version="v1")
    changed = store.write(b"changed", artifact_type="raw_data", metadata_version="v1")

    assert repeated == first
    assert changed.uri != first.uri
    assert changed.content_hash == content_hash(b"changed")
    assert store.read(first) == b"first"


def test_read_rejects_tampered_content_and_metadata_version_mismatch(tmp_path) -> None:
    store = ArtifactStore(tmp_path)
    artifact = store.write(b"immutable", artifact_type="report", metadata_version="v1")
    path = store.resolve(artifact.uri)
    path.write_bytes(b"tampered")

    with pytest.raises(ArtifactIntegrityError, match="RESULT_INTEGRITY_ERROR"):
        store.read(artifact)

    clean = store.write(b"versioned", artifact_type="report", metadata_version="v1")
    with pytest.raises(ArtifactVersionError, match="VERSION_MISMATCH"):
        store.read(clean, metadata_version="v2")


@pytest.mark.parametrize(
    "uri", ["artifact://raw_data/v1/../secret", "artifact://raw_data/v1/abc/extra"]
)
def test_resolve_rejects_path_traversal_and_invalid_reference(tmp_path, uri: str) -> None:
    store = ArtifactStore(tmp_path)

    with pytest.raises(ArtifactStoreError):
        store.resolve(uri)


def test_write_failure_leaves_no_completed_artifact(tmp_path, monkeypatch) -> None:
    store = ArtifactStore(tmp_path)

    def fail_link(*args, **kwargs):
        raise OSError("disk failure")

    monkeypatch.setattr("cross_border_agent.storage.artifacts.os.link", fail_link)

    with pytest.raises(ArtifactStoreError):
        store.write(b"not committed", artifact_type="raw_data", metadata_version="v1")

    assert list(tmp_path.rglob("*.bin")) == []


def test_concurrent_duplicate_submissions_share_one_immutable_artifact(tmp_path) -> None:
    store = ArtifactStore(tmp_path)

    with ThreadPoolExecutor(max_workers=4) as executor:
        references = list(
            executor.map(
                lambda _: store.write(b"same", artifact_type="clean_data", metadata_version="v1"),
                range(8),
            )
        )

    assert len({reference.uri for reference in references}) == 1
    assert store.read(references[0]) == b"same"
