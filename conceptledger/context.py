from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from conceptledger.captures import list_captures
from conceptledger.excerpts import extract_excerpts
from conceptledger.models import Paths
from conceptledger.store import (
    artifact_path,
    concept_meta,
    concept_state,
    git_revision,
    select_concept,
)


def _prompt_status(concept_dir: Path) -> dict[str, bool | str | None]:
    draft_path = concept_dir / "prompt.draft.md"
    approved_path = concept_dir / "prompt.md"
    has_draft = draft_path.is_file()
    has_approved = approved_path.is_file()
    if has_approved:
        if not has_draft:
            return {"status": "approved", "draft_matches_approved": None}
        matches = draft_path.read_text(encoding="utf-8") == approved_path.read_text(
            encoding="utf-8"
        )
        return {
            "status": "approved" if matches else "draft-changed-after-approval",
            "draft_matches_approved": matches,
        }
    if has_draft:
        return {"status": "draft", "draft_matches_approved": None}
    return {"status": "none", "draft_matches_approved": None}


def build_context(paths: Paths, selector: str | None = None) -> dict[str, Any]:
    concept_id = select_concept(paths, selector)
    concept_dir = paths.concept_dir(concept_id)
    artifacts: dict[str, str | None] = {}
    for name in ("idea", "review", "prompt-draft", "prompt"):
        path = artifact_path(paths, concept_id, name)
        artifacts[name] = str(path) if path.is_file() else None
    return {
        "project_root": str(paths.project_root),
        "source_revision": git_revision(paths.project_root),
        "concept_id": concept_id,
        "state": concept_state(concept_dir),
        "prompt_status": _prompt_status(concept_dir),
        "concept_dir": str(concept_dir),
        "captures": [str(path) for path in list_captures(paths, concept_id)],
        "artifacts": artifacts,
        "next_actions": _next_actions(concept_dir),
    }


def build_dossier(paths: Paths, selector: str | None = None) -> dict[str, Any]:
    context = build_context(paths, selector)
    concept_id = context["concept_id"]
    concept_dir = paths.concept_dir(concept_id)
    meta = concept_meta(paths, concept_id)
    current_head = git_revision(paths.project_root)
    review_revision = meta.get("review_source_revision")
    if review_revision is None or current_head is None:
        drift_status = "unknown"
    elif review_revision == current_head:
        drift_status = "ok"
    else:
        drift_status = "stale"

    artifacts: dict[str, dict[str, Any]] = {}
    for name in ("idea", "review", "prompt-draft", "prompt"):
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
            "status": drift_status,
        },
        "excerpts": extract_excerpts(concept_dir),
    }


def _next_actions(concept_dir: Path) -> list[str]:
    if not (concept_dir / "idea.md").is_file():
        return [
            "Inspect any temporary captures, transcribe handwriting, convert diagrams to ASCII, then write idea.md.",
            "Discuss the idea against the source tree before creating a plan.",
        ]
    if not (concept_dir / "review.md").is_file():
        return [
            "Inspect relevant source code and discuss alternatives with the user.",
            "Distill conclusions into review.md when the discussion is mature.",
        ]
    if not (concept_dir / "prompt.draft.md").is_file():
        return ["Build a downstream planning prompt as prompt.draft.md for human review."]
    if not (concept_dir / "prompt.md").is_file():
        return ["Review/edit prompt.draft.md and explicitly approve it."]
    return ["The concept has an approved prompt and is ready for downstream planning."]
