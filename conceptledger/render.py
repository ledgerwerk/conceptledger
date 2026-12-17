from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.markdown import Markdown
from rich.text import Text

_LIFECYCLE = ("captured", "idea", "reviewed", "concept-draft", "approved")
_STATE_ORDER = {state: index for index, state in enumerate(_LIFECYCLE)}


def render_dossier(
    dossier: dict[str, Any],
    *,
    full: bool = False,
    details: bool = False,
    console: Console | None = None,
) -> None:
    console = console or Console()
    render_header(dossier, console)
    render_summary(dossier, console)
    render_review(dossier, console)
    render_drift(dossier, console)
    render_readiness(dossier, console)
    render_planning_state(dossier, console)
    if details:
        render_details(dossier, console)
    if full:
        render_full_artifacts(dossier, console)
    render_next_action(dossier, console)


def render_header(dossier: dict[str, Any], console: Console) -> None:
    title = dossier.get("title") or dossier.get("id") or "Concept"
    console.print(
        Text(str(title), style="bold"), Text(str(dossier.get("state", "unknown")), style="cyan")
    )
    console.rule(style="dim")


def render_summary(dossier: dict[str, Any], console: Console) -> None:
    summary = dossier["excerpts"].get("idea_summary") or dossier["excerpts"].get("idea")
    if summary:
        console.print(Text("Idea", style="bold"))
        console.print(Markdown(summary))


def render_review(dossier: dict[str, Any], console: Console) -> None:
    excerpts = dossier["excerpts"]
    summary = excerpts.get("review_summary")
    if summary:
        console.print(Text("Review", style="bold"))
        console.print(Markdown(summary))
    questions = excerpts.get("open_questions")
    if questions:
        console.print(Text("Open questions", style="bold"))
        console.print(Markdown(questions))


def render_drift(dossier: dict[str, Any], console: Console) -> None:
    if not dossier.get("artifacts", {}).get("review", {}).get("path"):
        return
    messages = {
        "ok": ("✓ Source review is current", "bold green"),
        "stale": ("! Source changed since review", "bold red"),
        "unknown": ("? Source revision unavailable", "bold yellow"),
    }
    message, style = messages.get(
        dossier["drift"]["status"], ("? Source revision unavailable", "bold yellow")
    )
    console.print(Text("Source review", style="bold"))
    console.print(Text(message, style=style))


def render_readiness(dossier: dict[str, Any], console: Console) -> None:
    console.print(Text("Readiness", style="bold"))
    ready = "yes" if dossier.get("ready_for_planning") else "no"
    console.print(f"Ready for planning: {ready}")
    for label, key in (("Blockers", "blockers"), ("Warnings", "warnings")):
        values = dossier.get(key, [])
        console.print(f"{label}: {', '.join(values) if values else 'none'}")


def render_planning_state(dossier: dict[str, Any], console: Console) -> None:
    concept_status = dossier.get("concept_status", {}).get("status", "none")
    if concept_status == "none":
        return
    console.print(Text("Planning", style="bold"))
    if concept_status == "draft":
        console.print("Concept draft awaiting approval")
    elif concept_status == "approved":
        title = dossier["excerpts"].get("concept_title")
        console.print(f"✓ Approved: {title}" if title else "✓ Concept approved")
    elif concept_status == "draft-changed-after-approval":
        console.print(Text("! Draft differs from approved concept", style="bold yellow"))


def render_next_action(dossier: dict[str, Any], console: Console) -> None:
    actions = dossier.get("next_actions", [])
    if actions:
        console.print(Text("Next", style="bold"))
        console.print(f"→ {actions[0]}")


def render_details(dossier: dict[str, Any], console: Console) -> None:
    console.print(Text("Details", style="bold"))
    for label, key in (
        ("ID", "id"),
        ("Created", "created_at"),
        ("Updated", "updated_at"),
        ("Project root", "project_root"),
        ("Concept directory", "concept_dir"),
    ):
        value = dossier.get(key)
        if key in {"created_at", "updated_at"}:
            value = _format_timestamp(value)
        console.print(f"{label}: {value or 'unknown'}")

    drift = dossier["drift"]
    console.print(f"Review source revision: {_short_revision(drift.get('review_source_revision'))}")
    console.print(f"Current HEAD: {_short_revision(drift.get('current_head'))}")
    current = _STATE_ORDER.get(str(dossier.get("state", "")), -1)
    lifecycle = " · ".join(
        f"{'[x]' if index <= current else '[ ]'} {state}" for index, state in enumerate(_LIFECYCLE)
    )
    console.print(f"Lifecycle: {lifecycle}")

    console.print(Text("Captures", style="bold"))
    captures = dossier.get("captures", [])
    if captures:
        for path in captures:
            console.print(f"- {path}")
    else:
        console.print("None")

    console.print(Text("Artifacts", style="bold"))
    concept_dir = Path(dossier["concept_dir"])
    for name, artifact in dossier["artifacts"].items():
        path = artifact.get("path")
        relative_path = _relative_artifact_path(path, concept_dir) if path else "missing"
        console.print(f"{name}: {relative_path}")
        console.print(f"  Size: {_format_size(artifact.get('size'))}")
        console.print(f"  Modified: {_format_timestamp(artifact.get('mtime'))}")


def render_full_artifacts(dossier: dict[str, Any], console: Console) -> None:
    artifacts = dossier["artifacts"]
    for name in ("idea", "review"):
        path = artifacts[name].get("path")
        if path:
            render_markdown_artifact(name.title(), path, console)

    approved_path = artifacts["concept"].get("path")
    draft_path = artifacts["concept-draft"].get("path")
    concept_status = dossier.get("concept_status", {}).get("status", "none")
    if approved_path:
        render_markdown_artifact("Approved concept", approved_path, console)
    if draft_path and concept_status != "approved":
        if concept_status == "draft-changed-after-approval":
            console.print(Text("! Draft differs from approved concept", style="bold yellow"))
            render_markdown_artifact("Changed concept draft", draft_path, console)
        else:
            render_markdown_artifact("Concept draft", draft_path, console)


def render_markdown_artifact(title: str, path: str, console: Console) -> None:
    console.print(Text(title, style="bold"))
    console.print(Markdown(Path(path).read_text(encoding="utf-8")))


def _short_revision(revision: str | None) -> str:
    return revision[:12] if revision else "unknown"


def _format_timestamp(value: str | None) -> str:
    if not value:
        return "-"
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return value
    return timestamp.strftime("%Y-%m-%d %H:%M:%S %Z").strip()


def _format_size(size: int | None) -> str:
    if size is None:
        return "-"
    if size < 1024:
        return f"{size} B"
    value = float(size)
    for unit in ("KiB", "MiB", "GiB"):
        value /= 1024
        if value < 1024 or unit == "GiB":
            return f"{value:.1f} {unit}"
    return f"{value:.1f} GiB"


def _relative_artifact_path(path: str, concept_dir: Path) -> str:
    artifact_path = Path(path)
    try:
        return str(artifact_path.relative_to(concept_dir))
    except ValueError:
        return artifact_path.name
