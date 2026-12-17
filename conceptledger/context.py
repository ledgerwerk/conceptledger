from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from conceptledger.captures import list_captures
from conceptledger.excerpts import extract_excerpts
from conceptledger.models import ConceptAssessment, Paths
from conceptledger.store import artifact_path, concept_meta, git_revision, select_concept

_ARTIFACTS = ("idea", "review", "concept-draft", "concept")


def _sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def assess_concept(paths: Paths, concept_id: str) -> ConceptAssessment:
    meta = concept_meta(paths, concept_id)
    artifact_paths = {name: artifact_path(paths, concept_id, name) for name in _ARTIFACTS}
    hashes = {name: _sha256(path) for name, path in artifact_paths.items()}

    idea_hash = hashes["idea"]
    review_hash = hashes["review"]
    draft_hash = hashes["concept-draft"]
    approved_hash = hashes["concept"]

    idea_current = idea_hash is not None and meta.get("idea_sha256") == idea_hash
    review_current = (
        review_hash is not None
        and meta.get("review_sha256") == review_hash
        and meta.get("review_idea_sha256") == idea_hash
        and idea_hash is not None
    )
    handoff_current = (
        draft_hash is not None
        and meta.get("handoff_draft_sha256") == draft_hash
        and meta.get("handoff_review_sha256") == review_hash
        and review_hash is not None
        and review_current
    )
    approval_current = (
        approved_hash is not None
        and meta.get("approved_handoff_sha256") == approved_hash
        and approved_hash == draft_hash
        and handoff_current
    )

    current_head = git_revision(paths.project_root)
    review_revision = meta.get("review_source_revision")
    if review_hash is None or review_revision is None or current_head is None:
        source_status = "unknown"
    elif review_revision == current_head:
        source_status = "ok"
    else:
        source_status = "stale"

    blockers: list[str] = []
    warnings: list[str] = []
    if idea_hash is None:
        blockers.append("idea-missing")
    elif not idea_current:
        blockers.append("idea-content-hash-mismatch")

    if review_hash is None:
        blockers.append("review-missing")
    else:
        if idea_hash is None:
            blockers.append("review-orphaned")
        elif meta.get("review_idea_sha256") != idea_hash:
            blockers.append("review-stale-after-idea-change")
        if meta.get("review_sha256") != review_hash:
            blockers.append("review-content-hash-mismatch")
        if source_status == "stale":
            blockers.append("source-changed-since-review")
        elif source_status == "unknown":
            warnings.append("source-revision-unknown")

    if draft_hash is None:
        blockers.append("planning-handoff-missing")
    else:
        if review_hash is None or not review_current:
            blockers.append("handoff-orphaned")
        elif meta.get("handoff_review_sha256") != review_hash:
            blockers.append("handoff-stale-after-review-change")
        if meta.get("handoff_draft_sha256") != draft_hash:
            blockers.append("handoff-draft-content-hash-mismatch")

    if approved_hash is None:
        blockers.append("approval-missing")
    else:
        if not handoff_current:
            blockers.append("approved-handoff-orphaned")
        if not approval_current:
            blockers.append("approved-handoff-stale")

    stage = "captured"
    if idea_current:
        stage = "idea"
    if review_current:
        stage = "reviewed"
    if handoff_current:
        stage = "concept-draft"
    if approval_current:
        stage = "approved"

    ready = (
        idea_current
        and review_current
        and handoff_current
        and approval_current
        and source_status != "stale"
    )
    return ConceptAssessment(
        stage=stage,
        ready_for_planning=ready,
        blockers=tuple(blockers),
        warnings=tuple(warnings),
        idea_current=idea_current,
        review_current=review_current,
        handoff_current=handoff_current,
        approval_current=approval_current,
        source_status=source_status,
    )


def _concept_status(
    concept_dir: Path, assessment: ConceptAssessment
) -> dict[str, bool | str | None]:
    draft_path = concept_dir / "concept.draft.md"
    approved_path = concept_dir / "concept.md"
    has_draft = draft_path.is_file()
    has_approved = approved_path.is_file()
    matches = (
        draft_path.read_bytes() == approved_path.read_bytes()
        if has_draft and has_approved
        else None
    )
    if has_approved:
        if assessment.approval_current:
            status = "approved"
        elif matches is False:
            status = "draft-changed-after-approval"
        else:
            status = "stale"
        return {"status": status, "draft_matches_approved": matches}
    if has_draft:
        return {"status": "draft", "draft_matches_approved": None}
    return {"status": "none", "draft_matches_approved": None}


def _next_actions(assessment: ConceptAssessment) -> list[str]:
    if not assessment.idea_current:
        return [
            "Inspect captures, normalize the input, then store the current idea as idea.md.",
            "Discuss the idea against the source tree before creating a planning handoff.",
        ]
    if not assessment.review_current or assessment.source_status == "stale":
        return ["Review the current idea against the current source and update review.md."]
    if not assessment.handoff_current:
        return ["Build or update the planning handoff draft from the current review."]
    if not assessment.approval_current:
        return ["Show the current handoff draft and explicitly approve it."]
    return ["The concept is ready for downstream planning."]


def _context_payload(
    paths: Paths,
    concept_id: str,
    assessment: ConceptAssessment,
) -> dict[str, Any]:
    concept_dir = paths.concept_dir(concept_id)
    artifacts: dict[str, str | None] = {}
    for name in _ARTIFACTS:
        path = artifact_path(paths, concept_id, name)
        artifacts[name] = str(path) if path.is_file() else None
    return {
        "schema_version": 1,
        "project_root": str(paths.project_root),
        "source_revision": git_revision(paths.project_root),
        "concept_id": concept_id,
        "state": assessment.stage,
        "stage": assessment.stage,
        "ready_for_planning": assessment.ready_for_planning,
        "blockers": list(assessment.blockers),
        "warnings": list(assessment.warnings),
        "source_status": assessment.source_status,
        "lineage": {
            "idea_current": assessment.idea_current,
            "review_current": assessment.review_current,
            "handoff_current": assessment.handoff_current,
            "approval_current": assessment.approval_current,
        },
        "concept_status": _concept_status(concept_dir, assessment),
        "concept_dir": str(concept_dir),
        "captures": [str(path) for path in list_captures(paths, concept_id)],
        "artifacts": artifacts,
        "next_actions": _next_actions(assessment),
    }


def build_context(paths: Paths, selector: str | None = None) -> dict[str, Any]:
    concept_id = select_concept(paths, selector)
    assessment = assess_concept(paths, concept_id)
    return _context_payload(paths, concept_id, assessment)


def build_dossier(paths: Paths, selector: str | None = None) -> dict[str, Any]:
    concept_id = select_concept(paths, selector)
    assessment = assess_concept(paths, concept_id)
    context = _context_payload(paths, concept_id, assessment)
    concept_dir = paths.concept_dir(concept_id)
    meta = concept_meta(paths, concept_id)
    current_head = git_revision(paths.project_root)
    review_revision = meta.get("review_source_revision")

    artifacts: dict[str, dict[str, Any]] = {}
    for name in _ARTIFACTS:
        path = artifact_path(paths, concept_id, name)
        if path.is_file():
            stat = path.stat()
            mtime = datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()
            artifacts[name] = {"path": str(path), "size": stat.st_size, "mtime": mtime}
        else:
            artifacts[name] = {"path": None, "size": None, "mtime": None}

    return {
        **context,
        "id": concept_id,
        "title": meta.get("title"),
        "created_at": meta.get("created_at"),
        "updated_at": meta.get("updated_at"),
        "artifacts": artifacts,
        "drift": {
            "review_source_revision": review_revision,
            "current_head": current_head,
            "status": assessment.source_status,
        },
        "excerpts": extract_excerpts(concept_dir),
    }
