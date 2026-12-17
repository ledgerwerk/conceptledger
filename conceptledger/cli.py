from __future__ import annotations

import json
import sys
from importlib.resources import files
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from conceptledger import __version__
from conceptledger.captures import add_capture, camera_capture, clear_captures, list_captures
from conceptledger.context import assess_concept, build_context, build_dossier
from conceptledger.errors import (
    ConceptledgerError,
    ConceptNotFoundError,
    NotInitializedError,
)
from conceptledger.export import export_dossier
from conceptledger.project import DEFAULT_EXTERNAL_ROOT, init_project, load_paths
from conceptledger.render import render_dossier
from conceptledger.store import (
    approve_concept,
    artifact_path,
    get_active,
    list_concepts,
    new_concept,
    select_concept,
    set_active,
    write_artifact,
)

app = typer.Typer(
    no_args_is_help=True, help="Refine source-aware software concepts before planning."
)
capture_app = typer.Typer(no_args_is_help=True, help="Manage checkout-local image captures.")
idea_app = typer.Typer(no_args_is_help=True, help="Manage the normalized idea artifact.")
review_app = typer.Typer(no_args_is_help=True, help="Manage source-aware review conclusions.")
concept_app = typer.Typer(no_args_is_help=True, help="Manage the Planledger handoff concept.")
skill_app = typer.Typer(no_args_is_help=True, help="Show the installed Conceptledger agent skill.")
app.add_typer(capture_app, name="capture")
app.add_typer(idea_app, name="idea")
app.add_typer(review_app, name="review")
app.add_typer(concept_app, name="concept")
app.add_typer(skill_app, name="skill")
console = Console()


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(__version__)
        raise typer.Exit()


@app.callback()
def main_callback(
    ctx: typer.Context,
    version: Annotated[
        bool,
        typer.Option("--version", callback=_version_callback, is_eager=True, help="Show version."),
    ] = False,
    json_output: Annotated[
        bool, typer.Option("--json", help="Emit machine-readable JSON for read commands.")
    ] = False,
) -> None:
    del version
    ctx.ensure_object(dict)
    ctx.obj["json_output"] = json_output


@app.command()
def init(
    external_root: Annotated[
        str,
        typer.Option("--external-root", help="Project-relative Ledgercore external store root."),
    ] = DEFAULT_EXTERNAL_ROOT,
) -> None:
    """Register Conceptledger in the current source project."""
    paths = init_project(Path.cwd(), external_root=external_root)
    console.print("Conceptledger initialized")
    console.print(f"source:  {paths.project_root}")
    console.print(f"data:    {paths.data_root}")
    console.print(f"work:    {paths.work_root}")


@app.command("new")
def new_command(title: Annotated[str | None, typer.Argument()] = None) -> None:
    """Create and activate a new concept."""
    paths = load_paths(Path.cwd(), initialize_work=True)
    concept_id = new_concept(paths, title=title)
    console.print(concept_id)


@app.command("use")
def use_command(selector: str) -> None:
    """Set the active concept for this checkout."""
    paths = load_paths(Path.cwd(), initialize_work=True)
    set_active(paths, selector)
    console.print(select_concept(paths, selector))


@app.command("list")
def list_command(ctx: typer.Context) -> None:
    """List durable concepts for this project."""
    paths = load_paths(Path.cwd())
    active = get_active(paths)
    items = list_concepts(paths)
    assessments = {item.concept_id: assess_concept(paths, item.concept_id) for item in items}
    if ctx.obj.get("json_output"):
        payload = {
            "schema_version": 1,
            "concepts": [
                {
                    "active": item.concept_id == active,
                    "blockers": list(assessments[item.concept_id].blockers),
                    "created_at": item.created_at,
                    "id": item.concept_id,
                    "ready_for_planning": assessments[item.concept_id].ready_for_planning,
                    "stage": assessments[item.concept_id].stage,
                    "state": assessments[item.concept_id].stage,
                    "title": item.title,
                    "updated_at": item.updated_at,
                    "warnings": list(assessments[item.concept_id].warnings),
                }
                for item in items
            ],
        }
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
        return
    table = Table("Active", "ID", "State", "Title", "Created", "Updated")
    for item in items:
        table.add_row(
            "*" if item.concept_id == active else "",
            item.concept_id,
            assessments[item.concept_id].stage,
            item.title or "",
            item.created_at or "",
            item.updated_at or "",
        )
    console.print(table)


@app.command()
def status(
    ctx: typer.Context,
    selector: Annotated[str | None, typer.Argument()] = None,
    json_output: Annotated[
        bool, typer.Option("--json", help="Emit machine-readable JSON.")
    ] = False,
) -> None:
    """Show the active/latest concept and its lifecycle state."""
    paths = load_paths(Path.cwd())
    json_enabled = json_output or ctx.obj.get("json_output")
    if selector is None and not list_concepts(paths):
        if json_enabled:
            empty_payload = {
                "schema_version": 1,
                "state": "empty",
                "stage": "empty",
                "active_concept": None,
                "ready_for_planning": False,
                "blockers": ["concept-missing"],
                "warnings": [],
                "next_actions": ["Create a concept with `conceptledger new`."],
            }
            typer.echo(json.dumps(empty_payload, indent=2, sort_keys=True))
        else:
            console.print("No concepts exist. Create one with `conceptledger new`.")
        return
    payload = build_context(paths, selector)
    if json_enabled:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
        return
    console.print(f"State: {payload['state']}")
    console.print("Artifacts:")
    for name, path in payload["artifacts"].items():
        console.print(f"- {name}: {'present' if path else 'missing'}")
    console.print("Next actions:")
    for action in payload["next_actions"]:
        console.print(f"- {action}")


@app.command()
def context(
    ctx: typer.Context,
    selector: Annotated[str | None, typer.Argument()] = None,
    json_output: Annotated[
        bool, typer.Option("--json", help="Emit machine-readable JSON.")
    ] = False,
) -> None:
    """Emit agent-oriented context, including local capture paths."""
    paths = load_paths(Path.cwd())
    payload = build_context(paths, selector)
    if json_output or ctx.obj.get("json_output"):
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
        return
    typer.echo(f"# Conceptledger context\n\nProject root: {payload['project_root']}")
    typer.echo(f"Source revision: {payload['source_revision'] or 'unknown'}")
    typer.echo(f"Concept: {payload['concept_id']}\nState: {payload['state']}\n")
    typer.echo("## Temporary captures")
    if payload["captures"]:
        for path in payload["captures"]:
            typer.echo(f"- {path}")
    else:
        typer.echo("- none")
    typer.echo("\n## Durable artifacts")
    for name, path in payload["artifacts"].items():
        typer.echo(f"- {name}: {path or 'missing'}")
    typer.echo("\n## Next actions")
    for action in payload["next_actions"]:
        typer.echo(f"- {action}")


@app.command()
def view(
    ctx: typer.Context,
    selector: Annotated[str | None, typer.Argument()] = None,
    full: Annotated[bool, typer.Option("--full", help="Show complete artifact contents.")] = False,
    details: Annotated[bool, typer.Option("--details", help="Show diagnostic metadata.")] = False,
    json_output: Annotated[bool, typer.Option("--json", help="Emit the dossier as JSON.")] = False,
) -> None:
    """Render a human-facing concept view."""
    paths = load_paths(Path.cwd())
    dossier = build_dossier(paths, selector)
    if json_output or ctx.obj.get("json_output"):
        typer.echo(json.dumps(dossier, indent=2, sort_keys=True))
        return
    render_dossier(dossier, full=full, details=details, console=console)


@app.command()
def export(
    selector: Annotated[str | None, typer.Argument()] = None,
    file: Annotated[
        Path | None, typer.Option("--file", help="Write the dossier to a file.")
    ] = None,
) -> None:
    """Export a concept dossier as Markdown."""
    paths = load_paths(Path.cwd())
    markdown = export_dossier(build_dossier(paths, selector))
    if file is None:
        typer.echo(markdown, nl=False)
    else:
        file.write_text(markdown, encoding="utf-8")


@capture_app.command("add")
def capture_add(
    images: Annotated[list[Path], typer.Argument(help="One or more image files.")],
    concept: Annotated[str | None, typer.Option("--concept", "-c")] = None,
) -> None:
    paths = load_paths(Path.cwd(), initialize_work=True)
    concept_id = select_concept(paths, concept)
    for image in images:
        console.print(add_capture(paths, concept_id, image))


@capture_app.command("camera")
def capture_camera(
    concept: Annotated[str | None, typer.Option("--concept", "-c")] = None,
    camera: Annotated[int, typer.Option("--camera", help="Termux camera index.")] = 0,
) -> None:
    paths = load_paths(Path.cwd(), initialize_work=True)
    concept_id = select_concept(paths, concept)
    console.print(camera_capture(paths, concept_id, camera=camera))


@capture_app.command("list")
def capture_list(concept: Annotated[str | None, typer.Option("--concept", "-c")] = None) -> None:
    paths = load_paths(Path.cwd())
    concept_id = select_concept(paths, concept)
    for path in list_captures(paths, concept_id):
        typer.echo(str(path))


@capture_app.command("clear")
def capture_clear(
    concept: Annotated[str | None, typer.Option("--concept", "-c")] = None,
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Skip confirmation.")] = False,
) -> None:
    paths = load_paths(Path.cwd())
    concept_id = select_concept(paths, concept)
    captures = list_captures(paths, concept_id)
    if captures and not yes:
        typer.confirm(f"Delete {len(captures)} local capture(s)?", abort=True)
    count = clear_captures(paths, concept_id)
    console.print(f"Deleted {count} capture(s)")


def _artifact_set(
    kind: str, file: Path, concept: str | None, *, record_revision: bool = False
) -> None:
    paths = load_paths(Path.cwd())
    concept_id = select_concept(paths, concept)
    content = file.read_text(encoding="utf-8")
    path = write_artifact(paths, concept_id, kind, content, record_revision=record_revision)
    console.print(path)


def _artifact_show(kind: str, concept: str | None) -> None:
    paths = load_paths(Path.cwd())
    concept_id = select_concept(paths, concept)
    path = artifact_path(paths, concept_id, kind)
    if not path.is_file():
        raise ConceptledgerError(f"{path.name} does not exist")
    typer.echo(path.read_text(encoding="utf-8"), nl=False)


@idea_app.command("set")
def idea_set(
    file: Annotated[Path, typer.Option("--file", exists=True, dir_okay=False, readable=True)],
    concept: Annotated[str | None, typer.Option("--concept", "-c")] = None,
) -> None:
    """Store the reviewed transcription/ASCII representation as idea.md."""
    _artifact_set("idea", file, concept)


@idea_app.command("show")
def idea_show(concept: Annotated[str | None, typer.Option("--concept", "-c")] = None) -> None:
    _artifact_show("idea", concept)


@review_app.command("set")
def review_set(
    file: Annotated[Path, typer.Option("--file", exists=True, dir_okay=False, readable=True)],
    concept: Annotated[str | None, typer.Option("--concept", "-c")] = None,
) -> None:
    """Store distilled source-aware conclusions and record the source Git revision."""
    _artifact_set("review", file, concept, record_revision=True)


@review_app.command("show")
def review_show(concept: Annotated[str | None, typer.Option("--concept", "-c")] = None) -> None:
    _artifact_show("review", concept)


@concept_app.command("set")
def concept_set(
    file: Annotated[Path, typer.Option("--file", exists=True, dir_okay=False, readable=True)],
    concept: Annotated[str | None, typer.Option("--concept", "-c")] = None,
) -> None:
    """Write concept.draft.md; approval is a separate human-visible step."""
    _artifact_set("concept-draft", file, concept)


@concept_app.command("show")
def concept_show(
    concept: Annotated[str | None, typer.Option("--concept", "-c")] = None,
    draft: Annotated[
        bool, typer.Option("--draft", help="Show the draft instead of approved concept.")
    ] = False,
) -> None:
    _artifact_show("concept-draft" if draft else "concept", concept)


@concept_app.command("path")
def concept_path(
    concept: Annotated[str | None, typer.Option("--concept", "-c")] = None,
    draft: Annotated[bool, typer.Option("--draft")] = False,
) -> None:
    paths = load_paths(Path.cwd())
    concept_id = select_concept(paths, concept)
    path = artifact_path(paths, concept_id, "concept-draft" if draft else "concept")
    if not path.is_file():
        raise ConceptledgerError(f"{path.name} does not exist")
    typer.echo(str(path))


@concept_app.command("approve")
def concept_approve(
    concept: Annotated[str | None, typer.Option("--concept", "-c")] = None,
    yes: Annotated[
        bool,
        typer.Option(
            "--yes",
            "-y",
            help="Approve without confirmation; use only after explicit user authorization.",
        ),
    ] = False,
) -> None:
    paths = load_paths(Path.cwd())
    concept_id = select_concept(paths, concept)
    draft = artifact_path(paths, concept_id, "concept-draft")
    if not draft.is_file():
        raise ConceptledgerError("concept.draft.md does not exist")
    typer.echo(draft.read_text(encoding="utf-8"), nl=False)
    if not yes:
        typer.confirm("Approve this concept?", abort=True)
    console.print(approve_concept(paths, concept_id))


@skill_app.command("show")
def skill_show() -> None:
    """Print the packaged Conceptledger agent skill."""
    skill = files("conceptledger") / "skills" / "conceptledger" / "SKILL.md"
    typer.echo(skill.read_text(encoding="utf-8"), nl=False)


@skill_app.command("path")
def skill_path() -> None:
    """Print the installed path of the packaged agent skill."""
    skill = files("conceptledger") / "skills" / "conceptledger" / "SKILL.md"
    typer.echo(str(skill))


def _error_code(error: ConceptledgerError) -> str:
    if isinstance(error, NotInitializedError):
        return "not-initialized"
    if isinstance(error, ConceptNotFoundError):
        return "concept-not-found"
    return "conceptledger-error"


def run() -> None:
    try:
        app()
    except ConceptledgerError as exc:
        if "--json" in sys.argv[1:]:
            payload = {
                "schema_version": 1,
                "error": {"code": _error_code(exc), "message": str(exc)},
            }
            typer.echo(json.dumps(payload, indent=2, sort_keys=True))
        else:
            typer.echo(f"error: {exc}", err=True)
        raise SystemExit(1) from None
