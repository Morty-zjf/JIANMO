"""Safe local persistence for T10 workflow and LangGraph checkpoints."""

from __future__ import annotations

import base64
import json
import os
import tempfile
from collections import defaultdict
from pathlib import Path
from threading import RLock
from typing import Any, Sequence

from langgraph.checkpoint.memory import InMemorySaver


class CheckpointError(RuntimeError):
    """Raised when a checkpoint cannot be safely restored."""


class FileCheckpointStore:
    """Immutable semantic checkpoints used for the T10 audit trail."""

    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    def write(self, key: str, state: dict[str, object]) -> Path:
        if not key or "/" in key or "\\" in key or ".." in key:
            raise CheckpointError("CHECKPOINT_INTEGRITY_ERROR")
        self._root.mkdir(parents=True, exist_ok=True)
        path = self._root / f"{key}.json"
        value = json.dumps(state, sort_keys=True, separators=(",", ":"))
        if path.exists():
            if path.read_text(encoding="utf-8") != value:
                raise CheckpointError("VERSION_MISMATCH")
            return path
        handle, temporary_name = tempfile.mkstemp(
            dir=self._root, prefix=".checkpoint-", suffix=".tmp"
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                stream.write(value)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary, path)
            except FileExistsError:
                if path.read_text(encoding="utf-8") != value:
                    raise CheckpointError("VERSION_MISMATCH")
        except OSError as error:
            raise CheckpointError("CHECKPOINT_WRITE_FAILED") from error
        finally:
            temporary.unlink(missing_ok=True)
        return path

    def read(self, key: str) -> dict[str, object]:
        if not key or "/" in key or "\\" in key or ".." in key:
            raise CheckpointError("CHECKPOINT_INTEGRITY_ERROR")
        try:
            value = json.loads((self._root / f"{key}.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise CheckpointError("CHECKPOINT_INTEGRITY_ERROR") from error
        if not isinstance(value, dict):
            raise CheckpointError("CHECKPOINT_INTEGRITY_ERROR")
        return value


class PersistentMemorySaver(InMemorySaver):
    """A JSON-backed LangGraph saver for serializable, local-only T10 state."""

    def __init__(self, root: Path) -> None:
        super().__init__()
        self._root = root.resolve()
        self._path = self._root / "langgraph-checkpoints.json"
        self._lock = RLock()
        if self._path.exists():
            self._load()

    def put(self, config, checkpoint, metadata, new_versions):  # type: ignore[no-untyped-def]
        with self._lock:
            result = super().put(config, checkpoint, metadata, new_versions)
            self._persist()
            return result

    def put_writes(
        self, config, writes: Sequence[tuple[str, Any]], task_id: str, task_path: str = ""
    ) -> None:  # type: ignore[no-untyped-def]
        with self._lock:
            super().put_writes(config, writes, task_id, task_path)
            self._persist()

    def delete_thread(self, thread_id: str) -> None:
        with self._lock:
            super().delete_thread(thread_id)
            self._persist()

    @staticmethod
    def _encoded(value: tuple[str, bytes]) -> list[str]:
        return [value[0], base64.b64encode(value[1]).decode("ascii")]

    @staticmethod
    def _decoded(value: list[str]) -> tuple[str, bytes]:
        if len(value) != 2 or not isinstance(value[0], str) or not isinstance(value[1], str):
            raise CheckpointError("CHECKPOINT_INTEGRITY_ERROR")
        return value[0], base64.b64decode(value[1], validate=True)

    def _payload(self) -> dict[str, object]:
        storage: list[dict[str, object]] = []
        for thread_id, namespaces in self.storage.items():
            for namespace, checkpoints in namespaces.items():
                for checkpoint_id, (checkpoint, metadata, parent) in checkpoints.items():
                    storage.append(
                        {
                            "thread_id": thread_id,
                            "namespace": namespace,
                            "checkpoint_id": checkpoint_id,
                            "checkpoint": self._encoded(checkpoint),
                            "metadata": self._encoded(metadata),
                            "parent": parent,
                        }
                    )
        writes: list[dict[str, object]] = []
        for (thread_id, namespace, checkpoint_id), entries in self.writes.items():
            for (task_id, index), (stored_task, channel, value, task_path) in entries.items():
                writes.append(
                    {
                        "thread_id": thread_id,
                        "namespace": namespace,
                        "checkpoint_id": checkpoint_id,
                        "task_id": task_id,
                        "index": index,
                        "stored_task": stored_task,
                        "channel": channel,
                        "value": self._encoded(value),
                        "task_path": task_path,
                    }
                )
        blobs = [
            {
                "thread_id": thread_id,
                "namespace": namespace,
                "channel": channel,
                "version": version,
                "value": self._encoded(value),
            }
            for (thread_id, namespace, channel, version), value in self.blobs.items()
        ]
        return {"version": 1, "storage": storage, "writes": writes, "blobs": blobs}

    def _persist(self) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        handle, temporary_name = tempfile.mkstemp(
            dir=self._root, prefix=".langgraph-", suffix=".tmp"
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as stream:
                json.dump(self._payload(), stream, sort_keys=True, separators=(",", ":"))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self._path)
        except (OSError, TypeError) as error:
            raise CheckpointError("CHECKPOINT_WRITE_FAILED") from error
        finally:
            temporary.unlink(missing_ok=True)

    def _load(self) -> None:
        try:
            payload = json.loads(self._path.read_text(encoding="utf-8"))
            if payload.get("version") != 1:
                raise ValueError("unsupported checkpoint version")
            self.storage = defaultdict(lambda: defaultdict(dict))
            self.writes = defaultdict(dict)
            self.blobs = {}
            for entry in payload["storage"]:
                self.storage[entry["thread_id"]][entry["namespace"]][entry["checkpoint_id"]] = (
                    self._decoded(entry["checkpoint"]),
                    self._decoded(entry["metadata"]),
                    entry["parent"],
                )
            for entry in payload["writes"]:
                self.writes[(entry["thread_id"], entry["namespace"], entry["checkpoint_id"])][
                    (entry["task_id"], entry["index"])
                ] = (
                    entry["stored_task"],
                    entry["channel"],
                    self._decoded(entry["value"]),
                    entry["task_path"],
                )
            for entry in payload["blobs"]:
                key = (
                    entry["thread_id"],
                    entry["namespace"],
                    entry["channel"],
                    entry["version"],
                )
                self.blobs[key] = self._decoded(entry["value"])
        except (OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            raise CheckpointError("CHECKPOINT_INTEGRITY_ERROR") from error
