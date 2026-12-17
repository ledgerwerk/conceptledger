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


@pytest.mark.parametrize(
    "heading",
    ["Assessment", "Executive verdict", "Preferred direction", "Conclusion", "Summary"],
)
def test_review_summary_and_open_questions_are_semantic(tmp_path: Path, heading: str) -> None:
    concept = tmp_path / "concept"
    concept.mkdir()
    (concept / "review.md").write_text(
        f"# Review: Example\n\n## {heading}\nA useful conclusion.\n\n"
        "## Open questions\n\n- Which export shape is required?\n",
        encoding="utf-8",
    )

    excerpts = extract_excerpts(concept)

    assert excerpts["review_summary"] == "A useful conclusion."
    assert excerpts["open_questions"] == "- Which export shape is required?"
    assert excerpts["review"] == "- Which export shape is required?"


def test_legacy_review_summary_falls_back_to_first_body_paragraph(tmp_path: Path) -> None:
    concept = tmp_path / "concept"
    concept.mkdir()
    (concept / "review.md").write_text(
        "# Review\n\nThis older review has no canonical assessment heading.\n\n"
        "## Decision\nA later paragraph.\n",
        encoding="utf-8",
    )

    excerpts = extract_excerpts(concept)

    assert excerpts["review_summary"] == "This older review has no canonical assessment heading."
    assert excerpts["open_questions"] is None


def test_concept_excerpts_use_first_nonempty_title_line(tmp_path: Path) -> None:
    concept = tmp_path / "concept"
    concept.mkdir()
    (concept / "concept.draft.md").write_text("\n# Draft title\n\nBody\n", encoding="utf-8")
    (concept / "concept.md").write_text("# Approved title\n\nBody\n", encoding="utf-8")

    excerpts = extract_excerpts(concept)
    assert excerpts["concept-draft"] == "# Draft title"
    assert excerpts["concept"] == "# Approved title"


def test_semantic_idea_summary_and_concept_titles_are_exposed(tmp_path: Path) -> None:
    concept = tmp_path / "concept"
    concept.mkdir()
    (concept / "idea.md").write_text(
        "# Idea\n\nThe key problem is hard to inspect.\n", encoding="utf-8"
    )
    (concept / "concept.draft.md").write_text("\n# Plan: Draft title\n\nBody\n", encoding="utf-8")
    (concept / "concept.md").write_text("# Plan: Approved title\n\nBody\n", encoding="utf-8")

    excerpts = extract_excerpts(concept)

    assert excerpts["idea_summary"] == "The key problem is hard to inspect."
    assert excerpts["concept_draft_title"] == "Plan: Draft title"
    assert excerpts["concept_title"] == "Plan: Approved title"
    assert excerpts["concept-draft"] == "# Plan: Draft title"
    assert excerpts["concept"] == "# Plan: Approved title"


def test_missing_artifacts_have_no_excerpt(tmp_path: Path) -> None:
    excerpts = extract_excerpts(tmp_path / "concept")

    assert excerpts == {
        "idea": None,
        "review": None,
        "concept-draft": None,
        "concept": None,
        "idea_summary": None,
        "review_summary": None,
        "open_questions": None,
        "concept_draft_title": None,
        "concept_title": None,
    }
