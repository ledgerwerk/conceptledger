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


def test_view_json_emits_dossier_and_defaults_to_active_concept(
    tmp_path: Path, monkeypatch
) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="View test")
    write_artifact(paths, concept_id, "idea", "# Idea\n\nA short summary.\n")
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    runner = CliRunner()

    global_json = runner.invoke(cli.app, ["--json", "view"])
    local_json = runner.invoke(cli.app, ["view", "--json"])

    assert global_json.exit_code == 0, global_json.output
    assert local_json.exit_code == 0, local_json.output
    dossier = json.loads(global_json.output)
    assert dossier == json.loads(local_json.output)
    assert dossier["id"] == concept_id
    assert dossier["title"] == "View test"
    assert dossier["state"] == "idea"
    assert dossier["artifacts"]["idea"]["size"] > 0
    assert dossier["excerpts"]["idea"] == "A short summary."
    assert set(dossier["drift"]) == {"review_source_revision", "current_head", "status"}


def test_view_renders_dossier_and_full_artifact_contents(tmp_path: Path, monkeypatch) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="Readable view")
    write_artifact(
        paths,
        concept_id,
        "idea",
        "# Idea\n\nShort excerpt.\n\n## Details\nComplete artifact body.\n",
    )
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    runner = CliRunner()

    excerpt_output = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=excerpt_output, force_terminal=False))
    excerpt_result = runner.invoke(cli.app, ["view"])
    assert excerpt_result.exit_code == 0, excerpt_result.output
    rendered = excerpt_output.getvalue()
    assert "Lifecycle" in rendered
    assert "Drift: unknown" in rendered
    assert "Captures" in rendered
    assert "Artifacts" in rendered
    assert "Excerpts" in rendered
    assert "Short excerpt." in rendered
    assert "Complete artifact body." not in rendered
    assert "Next actions" in rendered

    full_output = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=full_output, force_terminal=False))
    full_result = runner.invoke(cli.app, ["view", "--full"])
    assert full_result.exit_code == 0, full_result.output
    full_rendered = full_output.getvalue()
    assert "Full artifact contents" in full_rendered
    assert "Complete artifact body." in full_rendered
    assert "Excerpts" not in full_rendered
