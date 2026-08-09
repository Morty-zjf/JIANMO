import csv
import hashlib
import json
from pathlib import Path

import pytest

REPOSITORY_ROOT = Path(__file__).parents[3]
METADATA_PATH = REPOSITORY_ROOT / "data" / "r1_asset_metadata.json"
LABEL_DICTIONARY_PATH = REPOSITORY_ROOT / "data" / "r1_label_dictionary.json"


@pytest.mark.local_assets
def test_r1_snapshot_metadata_matches_the_local_poc_asset() -> None:
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    snapshot_path = REPOSITORY_ROOT / metadata["asset"]["local_path"]

    assert snapshot_path.is_file()
    assert _sha256(snapshot_path.read_bytes()) == metadata["asset"]["sha256"]
    assert metadata["license"]["allowed_uses"] == ["local_poc_analysis"]
    assert metadata["license"]["redistribution"] == "prohibited"
    assert metadata["scope"]["market"] == "unknown"
    assert metadata["scope"]["language"] == "unknown"
    assert metadata["quality_expectations"]["expected_readiness"] == "degraded"
    assert metadata["quality_expectations"]["expected_association_coverage"] == {
        "market": 0,
        "product_id": 0,
    }


@pytest.mark.local_assets
def test_r1_fixed_slice_contains_no_raw_review_content() -> None:
    metadata = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
    label_dictionary = json.loads(LABEL_DICTIONARY_PATH.read_text(encoding="utf-8"))
    snapshot_path = REPOSITORY_ROOT / metadata["asset"]["local_path"]
    expected_hashes = metadata["fixed_evaluation_slice"]["record_hashes"]

    with snapshot_path.open(encoding="utf-8", newline="") as snapshot:
        reader = csv.DictReader(snapshot)
        rows = {index: row for index, row in enumerate(reader, start=1) if index in {1, 100, 1000}}

    assert list(reader.fieldnames or []) == metadata["asset"]["headers"]
    assert set(rows) == {1, 100, 1000}
    assert {str(index): _record_hash(row) for index, row in rows.items()} == expected_hashes
    assert label_dictionary["definition_status"] == "unknown"
    assert label_dictionary["allowed_uses"] == []


def _record_hash(record: dict[str, str]) -> str:
    canonical = json.dumps(
        record, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode()
    return _sha256(canonical)


def _sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()
