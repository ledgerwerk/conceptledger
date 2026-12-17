from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from conceptledger.errors import ConceptledgerError, ConceptNotFoundError
from conceptledger.models import Paths
from conceptledger.store import (
    approve_concept,
    concept_meta,
    concept_state,
    list_concepts,
    new_concept,
    resolve_concept,
    write_artifact,
)


def paths(tmp_path: Path) -> Paths:
    data = tmp_path / "data"
    work = tmp_path / "work"
    data.mkdir()
    work.mkdir()
    return Paths(tmp_path, tmp_path / "config.toml", data, work)


def test_concept_lifecycle(tmp_path: Path) -> None:
    p = paths(tmp_path)
    cid = new_concept(p, title="Refactor boundary")
    concept = p.concept_dir(cid)
    assert concept_state(concept) == "captured"

    write_artifact(p, cid, "idea", "# Idea\n")
    assert concept_state(concept) == "idea"

    write_artifact(p, cid, "review", "# Review\n")
    assert concept_state(concept) == "reviewed"

    write_artifact(p, cid, "concept-draft", "Do the planning.\n")
    assert concept_state(concept) == "concept-draft"

    approve_concept(p, cid)
    assert concept_state(concept) == "approved"
    assert (concept / "concept.md").read_text() == "Do the planning.\n"


def test_resolve_concept_only_accepts_inventory_ids_and_prefixes(tmp_path: Path) -> None:
    p = paths(tmp_path)
    concept_id = new_concept(p)
    (p.concepts_root / "concept-foo").mkdir()
    outside = tmp_path / "existing-directory"
    outside.mkdir()

    assert resolve_concept(p, concept_id) == concept_id
    assert resolve_concept(p, concept_id[:-1]) == concept_id

    selectors = (
        "/tmp",
        "../outside",
        "../../outside",
        "concept-foo/../../outside",
        str(outside),
        "concept-550e8400-e29b-41d4-a716-446655440000",
        "concept-foo",
    )
    for selector in selectors:
        with pytest.raises(ConceptNotFoundError):
            resolve_concept(p, selector)


def test_symlinked_concept_directory_is_not_in_inventory(tmp_path: Path) -> None:
    p = paths(tmp_path)
    p.concepts_root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    concept_id = "concept-018f0000-0000-7000-8000-000000000000"
    (p.concepts_root / concept_id).symlink_to(outside, target_is_directory=True)

    assert list_concepts(p) == []
    with pytest.raises(ConceptNotFoundError):
        resolve_concept(p, concept_id)


def test_concept_metadata_validation_and_unknown_field_preservation(tmp_path: Path) -> None:
    p = paths(tmp_path)
    concept_id = new_concept(p)
    meta_path = p.concept_dir(concept_id) / "meta.toml"

    cases = (
        ("[broken", "invalid concept metadata"),
        (
            f'schema_version = 2\nid = "{concept_id}"\n',
            "unsupported concept metadata schema_version",
        ),
        ("schema_version = 1\n", "invalid or missing concept ID"),
        (
            'schema_version = 1\nid = "concept-foo"\n',
            "invalid or missing concept ID",
        ),
        (
            'schema_version = 1\nid = "concept-018f0000-0000-7000-8000-000000000000"\n',
            "does not match directory",
        ),
    )
    for content, message in cases:
        meta_path.write_text(content, encoding="utf-8")
        with pytest.raises(ConceptledgerError, match=message):
            list_concepts(p)

    meta_path.write_text(
        f'schema_version = 1\nid = "{concept_id}"\nfuture_field = "preserved"\n',
        encoding="utf-8",
    )
    write_artifact(p, concept_id, "idea", "# Idea\n")
    assert concept_meta(p, concept_id)["future_field"] == "preserved"


def test_artifact_writes_record_content_hash_lineage(tmp_path: Path) -> None:
    p = paths(tmp_path)
    concept_id = new_concept(p)

    write_artifact(p, concept_id, "idea", "# Idea\n")
    idea_hash = hashlib.sha256(b"# Idea\n").hexdigest()
    assert concept_meta(p, concept_id)["idea_sha256"] == idea_hash

    write_artifact(p, concept_id, "review", "# Review\n", record_revision=True)
    review_hash = hashlib.sha256(b"# Review\n").hexdigest()
    meta = concept_meta(p, concept_id)
    assert meta["review_sha256"] == review_hash
    assert meta["review_idea_sha256"] == idea_hash

    write_artifact(p, concept_id, "concept-draft", "# Handoff\n")
    draft_hash = hashlib.sha256(b"# Handoff\n").hexdigest()
    meta = concept_meta(p, concept_id)
    assert meta["handoff_draft_sha256"] == draft_hash
    assert meta["handoff_review_sha256"] == review_hash

    approve_concept(p, concept_id)
    meta = concept_meta(p, concept_id)
    assert meta["approved_handoff_sha256"] == draft_hash
    assert meta["approved_at"]


def test_artifact_mutations_require_current_upstream_lineage(tmp_path: Path) -> None:
    p = paths(tmp_path)
    concept_id = new_concept(p)
    concept_dir = p.concept_dir(concept_id)
    review = concept_dir / "review.md"
    draft = concept_dir / "concept.draft.md"
    approved = concept_dir / "concept.md"

    with pytest.raises(ConceptledgerError, match="idea.md does not exist"):
        write_artifact(p, concept_id, "review", "# Review\n")
    with pytest.raises(ConceptledgerError, match="current review"):
        write_artifact(p, concept_id, "concept-draft", "# Handoff\n")
    assert not review.exists()
    assert not draft.exists()

    write_artifact(p, concept_id, "idea", "# Idea\n")
    with pytest.raises(ConceptledgerError, match="current review"):
        write_artifact(p, concept_id, "concept-draft", "# Handoff\n")
    write_artifact(p, concept_id, "review", "# Review 1\n", record_revision=True)
    write_artifact(p, concept_id, "concept-draft", "# Handoff 1\n")
    approve_concept(p, concept_id)
    approved_before_stale = approved.read_text(encoding="utf-8")

    write_artifact(p, concept_id, "idea", "# Idea changed\n")
    with pytest.raises(ConceptledgerError, match="current review"):
        write_artifact(p, concept_id, "concept-draft", "# Handoff 2\n")
    with pytest.raises(ConceptledgerError, match="current review"):
        approve_concept(p, concept_id)
    assert draft.read_text(encoding="utf-8") == "# Handoff 1\n"
    assert approved.read_text(encoding="utf-8") == approved_before_stale

    write_artifact(p, concept_id, "review", "# Review 2\n", record_revision=True)
    with pytest.raises(ConceptledgerError, match="stale"):
        approve_concept(p, concept_id)
    assert approved.read_text(encoding="utf-8") == approved_before_stale

    write_artifact(p, concept_id, "concept-draft", "# Handoff 2\n")
    approve_concept(p, concept_id)
    assert approved.read_text(encoding="utf-8") == "# Handoff 2\n"
