from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path
from typing import Any

from ledgercore import atomic_write_text, parse_uuid7, utc_now_iso, uuid7
from tomlkit import dumps, parse, table
from tomlkit.exceptions import TOMLKitError

from conceptledger.errors import ConceptledgerError, ConceptNotFoundError
from conceptledger.models import ConceptSummary, Paths


def _meta_path(paths: Paths, concept_id: str) -> Path:
    return paths.concept_dir(concept_id) / "meta.toml"


def _read_meta(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConceptledgerError(f"invalid concept metadata at {path}: file is missing")
    try:
        doc = parse(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, TOMLKitError) as exc:
        raise ConceptledgerError(f"invalid concept metadata at {path}: {exc}") from exc
    values = {str(key): value for key, value in doc.items()}
    version = values.get("schema_version")
    if not isinstance(version, int) or isinstance(version, bool) or version != 1:
        raise ConceptledgerError(
            f"unsupported concept metadata schema_version {version!r} at {path}"
        )
    concept_id = values.get("id")
    if not isinstance(concept_id, str) or not _is_concept_id(concept_id):
        raise ConceptledgerError(f"invalid or missing concept ID in metadata at {path}")
    if concept_id != path.parent.name:
        raise ConceptledgerError(
            f"concept metadata ID {concept_id!r} does not match directory {path.parent.name!r}"
        )
    return values


def concept_meta(paths: Paths, concept_id: str) -> dict[str, Any]:
    cid = resolve_concept(paths, concept_id)
    return _read_meta(_meta_path(paths, cid))


def _write_meta(path: Path, values: dict[str, Any]) -> None:
    doc = table()
    for key, value in sorted(values.items()):
        if value is not None:
            doc.add(key, value)
    text = dumps(doc)
    if not text.endswith("\n"):
        text += "\n"
    atomic_write_text(path, text)


def new_concept(paths: Paths, *, title: str | None = None) -> str:
    paths.concepts_root.mkdir(parents=True, exist_ok=True)
    concept_id = f"concept-{uuid7()}"
    concept_dir = paths.concept_dir(concept_id)
    concept_dir.mkdir(parents=False, exist_ok=False)
    now = utc_now_iso()
    _write_meta(
        concept_dir / "meta.toml",
        {
            "schema_version": 1,
            "id": concept_id,
            "title": title,
            "created_at": now,
            "updated_at": now,
        },
    )
    set_active(paths, concept_id)
    return concept_id


def _is_concept_id(value: str) -> bool:
    if not value.startswith("concept-"):
        return False
    uuid_text = value.removeprefix("concept-")
    try:
        parsed = parse_uuid7(uuid_text)
    except ValueError:
        return False
    return str(parsed) == uuid_text


def list_concepts(paths: Paths) -> list[ConceptSummary]:
    if not paths.concepts_root.is_dir():
        return []
    items: list[ConceptSummary] = []
    for entry in paths.concepts_root.iterdir():
        if (
            not entry.name.startswith("concept-")
            or entry.is_symlink()
            or not entry.is_dir()
            or not _is_concept_id(entry.name)
        ):
            continue
        meta = _read_meta(entry / "meta.toml")
        items.append(
            ConceptSummary(
                concept_id=entry.name,
                title=str(meta.get("title")) if meta.get("title") else None,
                created_at=str(meta.get("created_at")) if meta.get("created_at") else None,
                state=concept_state(entry),
                path=entry,
                updated_at=str(meta.get("updated_at")) if meta.get("updated_at") else None,
            )
        )
    items.sort(key=lambda item: (item.created_at or "", item.concept_id), reverse=True)
    return items


def set_active(paths: Paths, concept_id: str) -> None:
    resolve_concept(paths, concept_id)
    paths.work_root.mkdir(parents=True, exist_ok=True)
    atomic_write_text(paths.active_path, concept_id + "\n")


def get_active(paths: Paths) -> str | None:
    if not paths.active_path.is_file():
        return None
    value = paths.active_path.read_text(encoding="utf-8").strip()
    if not value:
        return None
    try:
        return resolve_concept(paths, value)
    except ConceptNotFoundError:
        return None


def select_concept(paths: Paths, selector: str | None) -> str:
    if selector:
        return resolve_concept(paths, selector)
    active = get_active(paths)
    if active:
        return active
    items = list_concepts(paths)
    if not items:
        raise ConceptNotFoundError("no concepts exist; run 'conceptledger new'")
    return items[0].concept_id


def resolve_concept(paths: Paths, selector: str) -> str:
    ids = [item.concept_id for item in list_concepts(paths)]
    if selector in ids:
        return selector
    matches = [concept_id for concept_id in ids if concept_id.startswith(selector)]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ConceptNotFoundError(f"ambiguous concept selector {selector!r}")
    raise ConceptNotFoundError(f"concept not found: {selector}")


def concept_state(concept_dir: Path) -> str:
    if (concept_dir / "concept.md").is_file():
        return "approved"
    if (concept_dir / "concept.draft.md").is_file():
        return "concept-draft"
    if (concept_dir / "review.md").is_file():
        return "reviewed"
    if (concept_dir / "idea.md").is_file():
        return "idea"
    return "captured"


def artifact_path(paths: Paths, concept_id: str, artifact: str) -> Path:
    allowed = {
        "idea": "idea.md",
        "review": "review.md",
        "concept-draft": "concept.draft.md",
        "concept": "concept.md",
    }
    try:
        filename = allowed[artifact]
    except KeyError as exc:
        raise ConceptledgerError(f"unsupported artifact {artifact!r}") from exc
    return paths.concept_dir(resolve_concept(paths, concept_id)) / filename


def _artifact_sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _current_review(paths: Paths, concept_id: str, meta: dict[str, Any]) -> bool:
    idea_hash = _artifact_sha256(artifact_path(paths, concept_id, "idea"))
    review_hash = _artifact_sha256(artifact_path(paths, concept_id, "review"))
    if idea_hash is None or review_hash is None:
        return False
    if (
        meta.get("idea_sha256") != idea_hash
        or meta.get("review_sha256") != review_hash
        or meta.get("review_idea_sha256") != idea_hash
    ):
        return False
    review_revision = meta.get("review_source_revision")
    current_revision = git_revision(paths.project_root)
    return not review_revision or not current_revision or review_revision == current_revision


def write_artifact(
    paths: Paths,
    concept_id: str,
    artifact: str,
    content: str,
    *,
    record_revision: bool = False,
) -> Path:
    cid = resolve_concept(paths, concept_id)
    path = artifact_path(paths, cid, artifact)
    meta_path = _meta_path(paths, cid)
    meta = _read_meta(meta_path)

    if artifact == "review" and not artifact_path(paths, cid, "idea").is_file():
        raise ConceptledgerError("idea.md does not exist")
    if artifact == "concept-draft" and not _current_review(paths, cid, meta):
        raise ConceptledgerError("a current review is required before writing concept.draft.md")

    if not content.endswith("\n"):
        content += "\n"
    atomic_write_text(path, content)

    artifact_hash = _artifact_sha256(path)
    meta["updated_at"] = utc_now_iso()
    if artifact == "idea":
        meta["idea_sha256"] = artifact_hash
    elif artifact == "review":
        meta["review_sha256"] = artifact_hash
        meta["review_idea_sha256"] = _artifact_sha256(artifact_path(paths, cid, "idea"))
        if record_revision:
            meta["review_source_revision"] = git_revision(paths.project_root)
    elif artifact == "concept-draft":
        meta["handoff_draft_sha256"] = artifact_hash
        meta["handoff_review_sha256"] = _artifact_sha256(artifact_path(paths, cid, "review"))
    _write_meta(meta_path, meta)
    return path


def approve_concept(paths: Paths, concept_id: str) -> Path:
    cid = resolve_concept(paths, concept_id)
    draft = artifact_path(paths, cid, "concept-draft")
    if not draft.is_file():
        raise ConceptledgerError("concept.draft.md does not exist")
    meta_path = _meta_path(paths, cid)
    meta = _read_meta(meta_path)
    if not _current_review(paths, cid, meta):
        raise ConceptledgerError("a current review is required for approval")
    draft_hash = _artifact_sha256(draft)
    review_hash = _artifact_sha256(artifact_path(paths, cid, "review"))
    if (
        meta.get("handoff_draft_sha256") != draft_hash
        or meta.get("handoff_review_sha256") != review_hash
    ):
        raise ConceptledgerError("concept.draft.md is stale; update it before approval")

    final = artifact_path(paths, cid, "concept")
    atomic_write_text(final, draft.read_text(encoding="utf-8"))
    meta["updated_at"] = utc_now_iso()
    meta["approved_handoff_sha256"] = _artifact_sha256(final)
    meta["approved_at"] = utc_now_iso()
    _write_meta(meta_path, meta)
    return final


def git_revision(project_root: Path) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(project_root), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    value = result.stdout.strip()
    return value or None
