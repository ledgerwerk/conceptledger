from __future__ import annotations

from pathlib import Path

import pytest

from conceptledger.excerpts import extract_excerpts


def test_idea_excerpt_uses_first_paragraph_under_title(tmp_path: Path) -> None:
    concept = tmp_path / "concept"
    concept.mkdir()
    (concept / "idea.md").write_text(
        "# Idea\n\nFirst paragraph.\ncontinued.\n\nSecond paragraph.\n\n## Problem\nProblem details.\n",
        encoding="utf-8",
    )

    assert extract_excerpts(concept)["idea"] == "First paragraph.\ncontinued."


def test_idea_excerpt_uses_problem_section_when_title_has_no_summary(tmp_path: Path) -> None:
    concept = tmp_path / "concept"
    concept.mkdir()
    (concept / "idea.md").write_text(
        "# Idea\n\n## Problem\nThe problem statement.\n\n## Goals\nLater section.\n",
        encoding="utf-8",
    )

    assert extract_excerpts(concept)["idea"] == "The problem statement."


def test_idea_excerpt_falls_back_to_first_ten_lines(tmp_path: Path) -> None:
    concept = tmp_path / "concept"
    concept.mkdir()
    lines = [f"line {number}" for number in range(1, 13)]
    (concept / "idea.md").write_text("\n".join(lines), encoding="utf-8")

    assert extract_excerpts(concept)["idea"] == "\n".join(lines[:10])


@pytest.mark.parametrize(
    "heading",
    ["Open questions", "Unresolved questions", "Open points", "Unresolved"],
)
def test_review_excerpt_recognizes_open_question_headings(tmp_path: Path, heading: str) -> None:
    concept = tmp_path / "concept"
    concept.mkdir()
    (concept / "review.md").write_text(
        f"# Review\n\n## {heading}\nQuestion to resolve.\n\n## Decision\nChosen approach.\n",
        encoding="utf-8",
    )

    assert extract_excerpts(concept)["review"] == "Question to resolve."


def test_review_excerpt_falls_back_to_first_ten_lines(tmp_path: Path) -> None:
    concept = tmp_path / "concept"
    concept.mkdir()
    lines = [f"line {number}" for number in range(1, 13)]
    (concept / "review.md").write_text("\n".join(lines), encoding="utf-8")

    assert extract_excerpts(concept)["review"] == "\n".join(lines[:10])


def test_prompt_excerpts_use_first_nonempty_title_line(tmp_path: Path) -> None:
    concept = tmp_path / "concept"
    concept.mkdir()
    (concept / "prompt.draft.md").write_text("\n# Draft title\n\nBody\n", encoding="utf-8")
    (concept / "prompt.md").write_text("# Approved title\n\nBody\n", encoding="utf-8")

    excerpts = extract_excerpts(concept)
    assert excerpts["prompt-draft"] == "# Draft title"
    assert excerpts["prompt"] == "# Approved title"


def test_missing_artifacts_have_no_excerpt(tmp_path: Path) -> None:
    excerpts = extract_excerpts(tmp_path / "concept")

    assert excerpts == {
        "idea": None,
        "review": None,
        "prompt-draft": None,
        "prompt": None,
    }
