from __future__ import annotations

from pathlib import Path
from typing import Any

from rich.console import Console
from rich.table import Table
from rich.text import Text

_LIFECYCLE = ("captured", "idea", "reviewed", "prompt-draft", "approved")
_STATE_ORDER = {state: index for index, state in enumerate(_LIFECYCLE)}


def render_dossier(
    dossier: dict[str, Any], *, full: bool = False, console: Console | None = None
) -> None:
    console = console or Console()
    title = dossier["title"] or dossier["id"]
    console.print(Text(str(title), style="bold"))

    metadata = Table.grid(padding=(0, 1))
    for label, key in (
        ("ID", "id"),
        ("State", "state"),
        ("Created", "created_at"),
        ("Updated", "updated_at"),
        ("Project", "project_root"),
    ):
        metadata.add_row(Text(label, style="bold"), Text(str(dossier.get(key) or "unknown")))
    console.print(Text("Metadata", style="bold"))
    console.print(metadata)

    console.print(Text("Lifecycle", style="bold"))
    current = _STATE_ORDER[dossier["state"]]
    for index, state in enumerate(_LIFECYCLE):
        marker = "[x]" if index <= current else "[ ]"
        console.print(Text(f"{marker} {state}"))

    drift = dossier["drift"]
    drift_style = {"stale": "bold red", "ok": "bold green", "unknown": "bold yellow"}[
        drift["status"]
    ]
    console.print(Text(f"Drift: {drift['status']}", style=drift_style))

    console.print(Text("Captures", style="bold"))
    if dossier["captures"]:
        for path in dossier["captures"]:
            console.print(Text(f"- {path}"))
    else:
        console.print(Text("None"))

    console.print(Text("Artifacts", style="bold"))
    artifacts = Table("Artifact", "Path", "Size", "Modified")
    for name, artifact in dossier["artifacts"].items():
        artifacts.add_row(
            Text(name),
            Text(artifact["path"] or "missing"),
            Text(str(artifact["size"]) if artifact["size"] is not None else "-"),
            Text(artifact["mtime"] or "-"),
        )
    console.print(artifacts)

    if full:
        console.print(Text("Full artifact contents", style="bold"))
        for name, artifact in dossier["artifacts"].items():
            path = artifact["path"]
            if path is not None:
                console.print(Text(name, style="bold"))
                console.print(Text(Path(path).read_text(encoding="utf-8"), end=""))
    else:
        console.print(Text("Excerpts", style="bold"))
        for name, excerpt in dossier["excerpts"].items():
            console.print(Text(name, style="bold"))
            console.print(Text(excerpt if excerpt is not None else "No excerpt available"))

    console.print(Text("Next actions", style="bold"))
    for action in dossier["next_actions"]:
        console.print(Text(f"- {action}"))
