"""Small serializable evidence and finding models."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Finding:
    check_id: str
    status: str
    message: str
    reported: Any = None
    computed: Any = None
    evidence: list[dict] = field(default_factory=list)
    details: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.status not in {"match", "mismatch", "review", "unverifiable"}:
            raise ValueError("Unknown finding status")

    def to_dict(self):
        return asdict(self)
