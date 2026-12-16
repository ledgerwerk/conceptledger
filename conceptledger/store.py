from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from ledgercore import atomic_write_text, utc_now_iso, uuid7
from tomlkit import dumps, parse, table

from conceptledger.errors import ConceptledgerError, ConceptNotFoundError
from conceptledger.models import ConceptSummary, Paths


def _meta_path(paths: Paths, concept_id: str) -> Path:
    return paths.concept_dir(concept_id) / "meta.toml"


def _read_meta(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    doc = parse(path.read_text(encoding="utf-8"))
    return {str(k): v for k, v in doc.items()}


def concept_meta(paths: Paths, concept_id: str) -> dict[str, Any]:
    cid = resolve_concept(paths, concept_id)
    return _read_meta(_meta_path(paths, cid))


def _write_meta(path: Path, values: dict[str, Any]) -> None:
    doc = table()
    for key in (
        "schema_version",
        "id",
        "title",
        "created_at",
        "updated_at",
        "review_source_revision",
        "prompt_approved_at",
    ):
        value = values.get(key)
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


def list_concepts(paths: Paths) -> list[ConceptSummary]:
    if not paths.concepts_root.is_dir():
        return []
    items: list[ConceptSummary] = []
    for entry in paths.concepts_root.iterdir():
        if not entry.is_dir() or not entry.name.startswith("concept-"):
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
    exact = paths.concept_dir(selector)
    if exact.is_dir():
        return selector
    matches = [
        item.concept_id for item in list_concepts(paths) if item.concept_id.startswith(selector)
    ]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise ConceptNotFoundError(f"ambiguous concept selector {selector!r}")
    raise ConceptNotFoundError(f"concept not found: {selector}")


def concept_state(concept_dir: Path) -> str:
    if (concept_dir / "prompt.md").is_file():
        return "approved"
    if (concept_dir / "prompt.draft.md").is_file():
        return "prompt-draft"
    if (concept_dir / "review.md").is_file():
        return "reviewed"
    if (concept_dir / "idea.md").is_file():
        return "idea"
    return "captured"


def artifact_path(paths: Paths, concept_id: str, artifact: str) -> Path:
    allowed = {
        "idea": "idea.md",
        "review": "review.md",
        "prompt-draft": "prompt.draft.md",
        "prompt": "prompt.md",
    }
    try:
        filename = allowed[artifact]
    except KeyError as exc:
        raise ConceptledgerError(f"unsupported artifact {artifact!r}") from exc
    return paths.concept_dir(resolve_concept(paths, concept_id)) / filename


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
    if not content.endswith("\n"):
        content += "\n"
    atomic_write_text(path, content)

    meta_path = _meta_path(paths, cid)
    meta = _read_meta(meta_path)
    meta["updated_at"] = utc_now_iso()
    if record_revision:
        revision = git_revision(paths.project_root)
        if revision:
            meta["review_source_revision"] = revision
    _write_meta(meta_path, meta)
    return path


def approve_prompt(paths: Paths, concept_id: str) -> Path:
    cid = resolve_concept(paths, concept_id)
    draft = artifact_path(paths, cid, "prompt-draft")
    if not draft.is_file():
        raise ConceptledgerError("prompt.draft.md does not exist")
    final = artifact_path(paths, cid, "prompt")
    atomic_write_text(final, draft.read_text(encoding="utf-8"))
    meta_path = _meta_path(paths, cid)
    meta = _read_meta(meta_path)
    meta["updated_at"] = utc_now_iso()
    meta["prompt_approved_at"] = utc_now_iso()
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
