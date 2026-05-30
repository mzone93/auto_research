from __future__ import annotations

import csv
import json
from pathlib import Path

from .models import Candidate


def load_candidates(path: str | Path) -> list[Candidate]:
    input_path = Path(path)
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    suffix = input_path.suffix.lower()
    if suffix == ".jsonl":
        return _load_jsonl(input_path)
    if suffix == ".json":
        return _load_json(input_path)
    if suffix == ".csv":
        return _load_csv(input_path)
    raise ValueError("Input must be .jsonl, .json, or .csv")


def _load_jsonl(path: Path) -> list[Candidate]:
    candidates: list[Candidate] = []
    for line_no, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            candidates.append(Candidate(**json.loads(line)))
        except TypeError as exc:
            raise ValueError(f"Invalid candidate at {path}:{line_no}: {exc}") from exc
    return candidates


def _load_json(path: Path) -> list[Candidate]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        raw = raw.get("candidates", [])
    return [Candidate(**item) for item in raw]


def _load_csv(path: Path) -> list[Candidate]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        return [Candidate(**{k: v for k, v in row.items() if v is not None}) for row in reader]
