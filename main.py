"""Explicit local commands for the T10 R1 M04 POC workflow."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from cross_border_agent.graph import M04Dependencies, M04Workflow
from cross_border_agent.schemas import (
    AnalysisRequest,
    AnalysisScope,
    DataSource,
    ModuleCode,
    RunMode,
)
from cross_border_agent.storage import ArtifactStore


def main() -> None:
    parser = argparse.ArgumentParser(description="Run or explicitly resume the local R1 M04 POC.")
    parser.add_argument("action", choices=("run", "resume", "export"))
    parser.add_argument("key", help="Stable task key used to resume this workflow")
    parser.add_argument("--runtime-root", type=Path, required=True)
    parser.add_argument("--approval-json", type=Path)
    args = parser.parse_args()

    workflow = M04Workflow(_dependencies(args.runtime_root), args.runtime_root / "checkpoints")
    if args.action == "run":
        result = workflow.run(args.key)
    elif args.action == "resume":
        if args.approval_json is None:
            parser.error("resume requires --approval-json")
        command = json.loads(args.approval_json.read_text(encoding="utf-8"))
        if not isinstance(command, dict):
            parser.error("approval JSON must be an object")
        result = workflow.resume(args.key, command)
    else:
        result = workflow.export(args.key)
    print(json.dumps(result.state, ensure_ascii=False, sort_keys=True, default=str))


def _dependencies(runtime_root: Path) -> M04Dependencies:
    metadata = json.loads(Path("data/r1_asset_metadata.json").read_text(encoding="utf-8"))
    now = datetime.now(timezone.utc)
    return M04Dependencies(
        request=AnalysisRequest(
            task_id=uuid4(),
            scenario_id=uuid4(),
            request_version=1,
            run_mode=RunMode.MODULE_ANALYSIS,
            selected_module=ModuleCode.M04,
            objective="R1 review analysis",
            scope=AnalysisScope(claim_scope="current_dataset_only"),
            requested_by="local-command",
            requested_at=now,
        ),
        source=DataSource(
            source_id=uuid4(),
            source_name=metadata["asset"]["source"],
            source_type="user_upload",
            official=False,
            real_time=False,
            license_or_permission="local_poc",
            retrieved_at=now,
            data_version=metadata["asset"]["snapshot_version"],
        ),
        asset_path=Path(metadata["asset"]["local_path"]),
        field_mapping={"rating": "Rating", "review_text": "Comment"},
        schema_version=metadata["asset"]["snapshot_version"],
        readiness_config_path=Path("configs/readiness/module_rules.yaml"),
        model_config_path=Path("configs/models.yaml"),
        gate_config_path=Path("configs/gates/module_m04_poc.yaml"),
        store=ArtifactStore(runtime_root / "artifacts"),
        audit_path=runtime_root / "approval" / "audit.jsonl",
        exports_root=runtime_root / "exports",
        evaluated_at=now,
    )


if __name__ == "__main__":
    main()
