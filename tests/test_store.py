from __future__ import annotations

from pathlib import Path

from conceptledger.models import Paths
from conceptledger.store import approve_prompt, concept_state, new_concept, write_artifact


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

    write_artifact(p, cid, "prompt-draft", "Do the planning.\n")
    assert concept_state(concept) == "prompt-draft"

    approve_prompt(p, cid)
    assert concept_state(concept) == "approved"
    assert (concept / "prompt.md").read_text() == "Do the planning.\n"
