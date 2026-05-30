from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any


@dataclass
class Candidate:
    title: str
    source: str = ""
    author: str = ""
    published_at: str = ""
    type: str = "article"
    url: str = ""
    content: str = ""
    metrics: dict[str, Any] = field(default_factory=dict)


@dataclass
class Analysis:
    candidate: Candidate
    score: float
    tags: list[str]
    pain_points: list[str]
    method_signals: list[str]
    metrics: list[str]
    summary: str
    core_method: str
    business_value: str
    offline_reproduction: str
    ab_test: str
    risks: str
    example: str
    is_key_source: bool = False
    is_recent: bool = True
    parsed_date: date | None = None
