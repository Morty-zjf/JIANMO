from pathlib import Path

import pytest

from cross_border_agent.graph.checkpoint import CheckpointError, FileCheckpointStore


def test_checkpoint_is_idempotent_and_version_safe(tmp_path: Path) -> None:
    store = FileCheckpointStore(tmp_path)
    state = {"state_version": 4, "current_report_id": "r1"}
    assert store.write("task-scenario", state) == store.write("task-scenario", state)
    assert store.read("task-scenario") == state
    with pytest.raises(CheckpointError, match="VERSION_MISMATCH"):
        store.write("task-scenario", {"state_version": 5})


def test_checkpoint_rejects_escape_and_missing_state(tmp_path: Path) -> None:
    store = FileCheckpointStore(tmp_path)
    with pytest.raises(CheckpointError, match="CHECKPOINT_INTEGRITY_ERROR"):
        store.write("../outside", {})
    with pytest.raises(CheckpointError, match="CHECKPOINT_INTEGRITY_ERROR"):
        store.read("missing")
