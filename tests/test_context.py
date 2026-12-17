from __future__ import annotations

import subprocess
from pathlib import Path

from conceptledger.context import assess_concept
from conceptledger.models import Paths
from conceptledger.store import approve_concept, new_concept, write_artifact


def paths(tmp_path: Path) -> Paths:
    data = tmp_path / "data"
    work = tmp_path / "work"
    data.mkdir()
    work.mkdir()
    return Paths(tmp_path, tmp_path / "config.toml", data, work)


def test_assessment_blocks_missing_and_orphaned_upstream_artifacts(tmp_path: Path) -> None:
    p = paths(tmp_path)
    concept_id = new_concept(p)
    assessment = assess_concept(p, concept_id)

    assert assessment.stage == "captured"
    assert not assessment.ready_for_planning
    assert "idea-missing" in assessment.blockers
    assert "review-missing" in assessment.blockers
    assert "planning-handoff-missing" in assessment.blockers

    concept_dir = p.concept_dir(concept_id)
    (concept_dir / "review.md").write_text("# Orphan review\n", encoding="utf-8")
    (concept_dir / "concept.draft.md").write_text("# Orphan handoff\n", encoding="utf-8")
    (concept_dir / "concept.md").write_text("# Orphan approval\n", encoding="utf-8")
    assessment = assess_concept(p, concept_id)

    assert assessment.stage == "captured"
    assert "review-orphaned" in assessment.blockers
    assert "handoff-orphaned" in assessment.blockers
    assert "approved-handoff-orphaned" in assessment.blockers


def test_assessment_tracks_lineage_and_unknown_source_warning(tmp_path: Path) -> None:
    p = paths(tmp_path)
    concept_id = new_concept(p)

    write_artifact(p, concept_id, "idea", "# Idea\n")
    write_artifact(p, concept_id, "review", "# Review 1\n", record_revision=True)
    assessment = assess_concept(p, concept_id)
    assert assessment.stage == "reviewed"
    assert assessment.review_current
    assert assessment.source_status == "unknown"
    assert "source-revision-unknown" in assessment.warnings

    write_artifact(p, concept_id, "idea", "# Idea changed\n")
    assessment = assess_concept(p, concept_id)
    assert assessment.stage == "idea"
    assert "review-stale-after-idea-change" in assessment.blockers

    write_artifact(p, concept_id, "review", "# Review 2\n", record_revision=True)
    write_artifact(p, concept_id, "concept-draft", "# Handoff 1\n")
    assert assess_concept(p, concept_id).handoff_current

    write_artifact(p, concept_id, "review", "# Review 3\n", record_revision=True)
    assessment = assess_concept(p, concept_id)
    assert assessment.stage == "reviewed"
    assert "handoff-stale-after-review-change" in assessment.blockers

    write_artifact(p, concept_id, "concept-draft", "# Handoff 2\n")
    approve_concept(p, concept_id)
    assessment = assess_concept(p, concept_id)
    assert assessment.ready_for_planning
    assert assessment.stage == "approved"
    assert assessment.warnings == ("source-revision-unknown",)

    write_artifact(p, concept_id, "concept-draft", "# Handoff changed\n")
    assessment = assess_concept(p, concept_id)
    assert not assessment.ready_for_planning
    assert "approved-handoff-stale" in assessment.blockers


def test_source_head_drift_blocks_readiness(tmp_path: Path) -> None:
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "config", "user.name", "Test"], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "config", "user.email", "test@example.invalid"],
        check=True,
    )
    source = tmp_path / "source.py"
    source.write_text("value = 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "source.py"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-m", "initial"], check=True)

    p = paths(tmp_path)
    concept_id = new_concept(p)
    write_artifact(p, concept_id, "idea", "# Idea\n")
    write_artifact(p, concept_id, "review", "# Review\n", record_revision=True)
    write_artifact(p, concept_id, "concept-draft", "# Handoff\n")
    approve_concept(p, concept_id)
    assert assess_concept(p, concept_id).ready_for_planning

    source.write_text("value = 2\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "source.py"], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-m", "changed source"], check=True)

    assessment = assess_concept(p, concept_id)
    assert assessment.source_status == "stale"
    assert not assessment.ready_for_planning
    assert "source-changed-since-review" in assessment.blockers
