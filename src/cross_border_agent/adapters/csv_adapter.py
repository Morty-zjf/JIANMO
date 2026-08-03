"""Strict UTF-8 CSV reader for explicitly supplied local files."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path


class CsvAdapterError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(message)


@dataclass(frozen=True)
class CsvRows:
    headers: list[str]
    rows: list[dict[str, str]]


def read_csv(path: Path) -> CsvRows:
    if path.suffix.lower() != ".csv":
        raise CsvAdapterError("UNSUPPORTED_FORMAT", "only CSV input is supported")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        raise CsvAdapterError("CONTRACT_VALIDATION_ERROR", "CSV must be readable UTF-8") from error
    if not text.strip():
        raise CsvAdapterError("CONTRACT_VALIDATION_ERROR", "CSV must include a header")
    reader = csv.DictReader(text.splitlines())
    if not reader.fieldnames or any(not name.strip() for name in reader.fieldnames):
        raise CsvAdapterError("CONTRACT_VALIDATION_ERROR", "CSV has an invalid header")
    rows = list(reader)
    if any(None in row for row in rows):
        raise CsvAdapterError("CONTRACT_VALIDATION_ERROR", "CSV row has too many columns")
    return CsvRows(headers=reader.fieldnames, rows=rows)
