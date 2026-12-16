from __future__ import annotations

import json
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
    assert listed == [
        {
            "active": True,
            "created_at": listed[0]["created_at"],
            "id": concept_id,
            "state": "idea",
            "title": "JSON contract",
            "updated_at": listed[0]["updated_at"],
        }
    ]
    assert status_global.exit_code == status_alias.exit_code == 0
    assert json.loads(status_global.output) == json.loads(status_alias.output)
    assert context_global.exit_code == context_alias.exit_code == 0
    context = json.loads(context_global.output)
    assert context == json.loads(context_alias.output)
    assert set(context) == {
        "project_root",
        "source_revision",
        "concept_id",
        "state",
        "prompt_status",
        "concept_dir",
        "captures",
        "artifacts",
        "next_actions",
    }


def test_status_json_guides_first_use_when_no_concepts_exist(tmp_path: Path, monkeypatch) -> None:
    paths = _paths(tmp_path)
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    runner = CliRunner()

    global_json = runner.invoke(cli.app, ["--json", "status"])
    local_json = runner.invoke(cli.app, ["status", "--json"])

    assert global_json.exit_code == local_json.exit_code == 0
    expected = {
        "state": "empty",
        "active_concept": None,
        "next_actions": ["Create a concept with `conceptledger new`."],
    }
    assert json.loads(global_json.output) == expected
    assert json.loads(local_json.output) == expected
