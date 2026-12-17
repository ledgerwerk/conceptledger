from __future__ import annotations

import json
from importlib.resources import files
from io import StringIO
from pathlib import Path

from rich.console import Console
from typer.testing import CliRunner

from conceptledger import cli
from conceptledger.models import Paths
from conceptledger.store import new_concept, write_artifact


def _paths(tmp_path: Path) -> Paths:
    data = tmp_path / "data"
    work = tmp_path / "work"
    data.mkdir()
    work.mkdir()
    return Paths(tmp_path, tmp_path / "config.toml", data, work)


def test_list_shows_active_concept_and_timestamps(tmp_path: Path, monkeypatch) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="Output contract")
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    output = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=output, force_terminal=False, width=200))

    result = CliRunner().invoke(cli.app, ["list"])

    assert result.exit_code == 0, result.output
    rendered = output.getvalue()
    assert "Active" in rendered
    assert "ID" in rendered
    assert "State" in rendered
    assert "Title" in rendered
    assert "Created" in rendered
    assert "Updated" in rendered
    assert "*" in rendered
    assert concept_id in rendered
    assert "Output contract" in rendered


def test_status_is_compact_with_artifact_checklist_and_next_actions(
    tmp_path: Path, monkeypatch
) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="Compact status")
    write_artifact(paths, concept_id, "idea", "# Idea\n\nSummary.\n")
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    output = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=output, force_terminal=False))

    result = CliRunner().invoke(cli.app, ["status"])

    assert result.exit_code == 0, result.output
    rendered = output.getvalue()
    assert "State: idea" in rendered
    assert "Artifacts:" in rendered
    assert "- idea: present" in rendered
    assert "- review: missing" in rendered
    assert "Next actions:" in rendered
    assert "Project:" not in rendered
    assert "Source revision:" not in rendered
    assert "Temporary captures:" not in rendered


def test_global_and_per_command_json_flags_are_compatible(tmp_path: Path, monkeypatch) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="JSON contract")
    write_artifact(paths, concept_id, "idea", "# Idea\n\nSummary.\n")
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    runner = CliRunner()

    list_result = runner.invoke(cli.app, ["--json", "list"])
    status_global = runner.invoke(cli.app, ["--json", "status"])
    status_alias = runner.invoke(cli.app, ["status", "--json"])
    context_global = runner.invoke(cli.app, ["--json", "context"])
    context_alias = runner.invoke(cli.app, ["context", "--json"])

    assert list_result.exit_code == 0, list_result.output
    listed = json.loads(list_result.output)
    assert listed["schema_version"] == 1
    assert len(listed["concepts"]) == 1
    concept = listed["concepts"][0]
    assert concept["active"] is True
    assert concept["created_at"]
    assert concept["id"] == concept_id
    assert concept["state"] == concept["stage"] == "idea"
    assert concept["ready_for_planning"] is False
    assert concept["blockers"]
    assert concept["title"] == "JSON contract"
    assert concept["updated_at"]
    assert status_global.exit_code == status_alias.exit_code == 0
    assert json.loads(status_global.output) == json.loads(status_alias.output)
    assert context_global.exit_code == context_alias.exit_code == 0
    context = json.loads(context_global.output)
    assert context == json.loads(context_alias.output)
    assert set(context) == {
        "schema_version",
        "project_root",
        "source_revision",
        "concept_id",
        "state",
        "stage",
        "ready_for_planning",
        "blockers",
        "warnings",
        "source_status",
        "lineage",
        "concept_status",
        "concept_dir",
        "captures",
        "artifacts",
        "next_actions",
    }
    assert context["schema_version"] == 1
    assert context["ready_for_planning"] is False


def test_status_json_guides_first_use_when_no_concepts_exist(tmp_path: Path, monkeypatch) -> None:
    paths = _paths(tmp_path)
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    runner = CliRunner()

    global_json = runner.invoke(cli.app, ["--json", "status"])
    local_json = runner.invoke(cli.app, ["status", "--json"])

    assert global_json.exit_code == local_json.exit_code == 0
    expected = {
        "schema_version": 1,
        "state": "empty",
        "stage": "empty",
        "active_concept": None,
        "ready_for_planning": False,
        "blockers": ["concept-missing"],
        "warnings": [],
        "next_actions": ["Create a concept with `conceptledger new`."],
    }
    assert json.loads(global_json.output) == expected
    assert json.loads(local_json.output) == expected


def test_concept_cli_lifecycle_uses_named_artifacts(tmp_path: Path, monkeypatch) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="CLI concept handoff")
    write_artifact(paths, concept_id, "idea", "# Idea\n")
    write_artifact(paths, concept_id, "review", "# Review\n", record_revision=True)
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    runner = CliRunner()
    draft_source = tmp_path / "handoff.md"
    draft_source.write_text("# Handoff\n\nReady for planning.\n", encoding="utf-8")

    set_result = runner.invoke(cli.app, ["concept", "set", "--file", str(draft_source)])
    draft_path = runner.invoke(cli.app, ["concept", "path", "--draft"])
    show_draft = runner.invoke(cli.app, ["concept", "show", "--draft"])
    approve_result = runner.invoke(cli.app, ["concept", "approve", "--yes"])
    final_path = runner.invoke(cli.app, ["concept", "path"])
    show_final = runner.invoke(cli.app, ["concept", "show"])

    assert set_result.exit_code == 0, set_result.output
    assert draft_path.exit_code == 0
    assert Path(draft_path.output.strip()).name == "concept.draft.md"
    assert show_draft.exit_code == 0 and show_draft.output == draft_source.read_text(
        encoding="utf-8"
    )
    assert approve_result.exit_code == 0, approve_result.output
    assert final_path.exit_code == 0
    assert Path(final_path.output.strip()).name == "concept.md"
    assert show_final.exit_code == 0 and show_final.output == draft_source.read_text(
        encoding="utf-8"
    )
    assert (paths.concept_dir(concept_id) / "concept.draft.md").is_file()
    assert (paths.concept_dir(concept_id) / "concept.md").is_file()


def test_skill_cli_shows_and_locates_packaged_skill() -> None:
    resource = files("conceptledger").joinpath("skills", "conceptledger", "SKILL.md")
    runner = CliRunner()

    shown = runner.invoke(cli.app, ["skill", "show"])
    path = runner.invoke(cli.app, ["skill", "path"])

    assert shown.exit_code == 0, shown.output
    assert shown.output == resource.read_text(encoding="utf-8")
    assert path.exit_code == 0, path.output
    assert Path(path.output.strip()).read_bytes() == resource.read_bytes()
