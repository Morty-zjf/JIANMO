from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from cross_border_agent.schemas import DataSource, ModuleCode
from cross_border_agent.services.data_preparation import prepare_module_data
from cross_border_agent.storage import ArtifactStore


def test_prepare_reviews_without_links_continues_degraded(tmp_path: Path) -> None:
    source_path = tmp_path / "reviews.csv"
    source_path.write_text("Rating,Comment\n5,Useful\n", encoding="utf-8")
    source = DataSource(
        uuid4(),
        "fixture",
        "user_upload",
        False,
        False,
        "isolated_poc",
        datetime(2026, 8, 3, tzinfo=timezone.utc),
        "v1",
    )

    result = prepare_module_data(
        store=ArtifactStore(tmp_path / "artifacts"),
        source=source,
        asset_path=source_path,
        data_kind="reviews",
        module=ModuleCode.M04,
        field_mapping={"rating": "Rating", "review_text": "Comment"},
        schema_version="v1",
        validation_config_path=Path("configs/readiness/module_rules.yaml"),
    )

    assert result.readiness.status.value == "degraded"
    assert result.readiness.llm_calls == 0
    assert result.clean_dataset is not None
    assert result.profile is not None
    assert result.transformations
    assert result.readiness.transformation_ids == [result.transformations[0].transformation_id]
    assert any(issue.code == "ASSOCIATION_COVERAGE_INCOMPLETE" for issue in result.issues)


def test_prepare_retains_mapping_issue_and_blocks_only_target(tmp_path: Path) -> None:
    source_path = tmp_path / "reviews.csv"
    source_path.write_text("Rating,Comment\n5,Useful\n", encoding="utf-8")
    source = DataSource(
        uuid4(),
        "fixture",
        "user_upload",
        False,
        False,
        "isolated_poc",
        datetime(2026, 8, 3, tzinfo=timezone.utc),
        "v1",
    )

    result = prepare_module_data(
        store=ArtifactStore(tmp_path / "artifacts"),
        source=source,
        asset_path=source_path,
        data_kind="reviews",
        module=ModuleCode.M04,
        field_mapping={},
        schema_version="v1",
        validation_config_path=Path("configs/readiness/module_rules.yaml"),
    )

    assert result.readiness.status.value == "blocked"
    assert result.clean_dataset is None
    assert result.transformations == []
    assert [issue.code for issue in result.issues] == [
        "FIELD_MAPPING_REQUIRED",
        "MISSING_REQUIRED_FIELDS",
    ]
