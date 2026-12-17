from __future__ import annotations

from pathlib import Path

_REVIEW_HEADINGS = {"open questions", "unresolved questions", "open points", "unresolved"}
_REVIEW_SUMMARY_HEADINGS = {
    "assessment",
    "executive verdict",
    "preferred direction",
    "conclusion",
    "summary",
}


def extract_excerpts(concept_dir: Path) -> dict[str, str | None]:
    review_path = concept_dir / "review.md"
    idea = _idea_excerpt(concept_dir / "idea.md")
    draft_title = _title_excerpt(concept_dir / "concept.draft.md")
    concept_title = _title_excerpt(concept_dir / "concept.md")
    return {
        "idea": idea,
        "review": _review_excerpt(review_path),
        "concept-draft": draft_title,
        "concept": concept_title,
        "idea_summary": idea,
        "review_summary": _review_summary(review_path),
        "open_questions": _open_questions(review_path),
        "concept_draft_title": _semantic_title(draft_title),
        "concept_title": _semantic_title(concept_title),
    }


def _read_lines(path: Path) -> list[str] | None:
    if not path.is_file():
        return None
    return path.read_text(encoding="utf-8").splitlines()


def _headings(lines: list[str]) -> list[tuple[int, int, str]]:
    headings = []
    for index, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            title = stripped[level:].strip().casefold()
            headings.append((index, level, title))
    return headings


def _section(lines: list[str], headings: list[tuple[int, int, str]], index: int) -> str | None:
    start, level, _ = headings[index]
    end = len(lines)
    for next_start, next_level, _ in headings[index + 1 :]:
        if next_level <= level:
            end = next_start
            break
    content = "\n".join(lines[start + 1 : end]).strip()
    return content or None


def _first_paragraph(lines: list[str]) -> str | None:
    paragraph: list[str] = []
    for line in lines:
        if not line.strip():
            if paragraph:
                return "\n".join(paragraph)
            continue
        paragraph.append(line)
    return "\n".join(paragraph) or None


def _idea_excerpt(path: Path) -> str | None:
    lines = _read_lines(path)
    if lines is None:
        return None
    headings = _headings(lines)
    if headings:
        first_heading = headings[0][0]
        end = headings[1][0] if len(headings) > 1 else len(lines)
        summary = _first_paragraph(lines[first_heading + 1 : end])
        if summary:
            return summary
    for index, (_, _, title) in enumerate(headings):
        if title == "problem":
            problem = _section(lines, headings, index)
            if problem:
                return _first_paragraph(problem.splitlines())
    return "\n".join(lines[:10]).strip() or None


def _review_excerpt(path: Path) -> str | None:
    lines = _read_lines(path)
    if lines is None:
        return None
    headings = _headings(lines)
    for index, (_, _, title) in enumerate(headings):
        if title in _REVIEW_HEADINGS:
            return _section(lines, headings, index)
    return "\n".join(lines[:10]).strip() or None


def _review_summary(path: Path) -> str | None:
    lines = _read_lines(path)
    if lines is None:
        return None
    headings = _headings(lines)
    for index, (_, _, title) in enumerate(headings):
        if title in _REVIEW_SUMMARY_HEADINGS:
            section = _section(lines, headings, index)
            if section:
                summary = _first_paragraph(section.splitlines())
                if summary:
                    return summary
    if headings:
        start = headings[0][0] + 1
        end = headings[1][0] if len(headings) > 1 else len(lines)
        return _first_paragraph(lines[start:end])
    return _first_paragraph(lines)


def _open_questions(path: Path) -> str | None:
    lines = _read_lines(path)
    if lines is None:
        return None
    headings = _headings(lines)
    for index, (_, _, title) in enumerate(headings):
        if title in _REVIEW_HEADINGS:
            section = _section(lines, headings, index)
            if section:
                return section
    return None


def _title_excerpt(path: Path) -> str | None:
    lines = _read_lines(path)
    if lines is None:
        return None
    return next((line.strip() for line in lines if line.strip()), None)


def _semantic_title(title: str | None) -> str | None:
    if title is None:
        return None
    stripped = title.strip()
    if stripped.startswith("#"):
        return stripped.lstrip("#").strip() or None
    return stripped
