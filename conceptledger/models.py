from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Paths:
    project_root: Path
    config_path: Path
    data_root: Path
    work_root: Path

    @property
    def concepts_root(self) -> Path:
        return self.data_root / "concepts"

    @property
    def active_path(self) -> Path:
        return self.work_root / "active.txt"

    def concept_dir(self, concept_id: str) -> Path:
        return self.concepts_root / concept_id

    def capture_dir(self, concept_id: str) -> Path:
        return self.work_root / "captures" / concept_id


@dataclass(frozen=True)
class ConceptSummary:
    concept_id: str
    title: str | None
    created_at: str | None
    state: str
    path: Path
    updated_at: str | None = None


@dataclass(frozen=True)
class ConceptAssessment:
    stage: str
    ready_for_planning: bool
    blockers: tuple[str, ...]
    warnings: tuple[str, ...]
    idea_current: bool
    review_current: bool
    handoff_current: bool
    approval_current: bool
    source_status: str
