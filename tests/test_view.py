from __future__ import annotations

import json
from io import StringIO
from pathlib import Path

from rich.console import Console
from typer.testing import CliRunner

from conceptledger import cli
from conceptledger.models import Paths
from conceptledger.store import approve_prompt, new_concept, write_artifact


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
    assert dossier["excerpts"]["idea_summary"] == "A short summary."
    assert dossier["prompt_status"] == {"status": "none", "draft_matches_approved": None}
    assert {
        "project_root",
        "source_revision",
        "concept_id",
        "state",
        "concept_dir",
        "captures",
        "artifacts",
        "next_actions",
        "id",
        "title",
        "created_at",
        "updated_at",
        "drift",
        "excerpts",
    } <= dossier.keys()
    assert {
        "idea",
        "review",
        "prompt-draft",
        "prompt",
        "idea_summary",
        "review_summary",
        "open_questions",
        "prompt_draft_title",
        "prompt_title",
    } == set(dossier["excerpts"])
    assert set(dossier["drift"]) == {"review_source_revision", "current_head", "status"}


def test_view_renders_semantic_dashboard_and_full_artifact_contents(
    tmp_path: Path, monkeypatch
) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="Readable view")
    write_artifact(
        paths,
        concept_id,
        "idea",
        "# Idea\n\nShort excerpt.\n\n## Details\nComplete artifact body.\n\n"
        "- First item.\n\n```python\nprint('rendered')\n```\n" + "content " * 150,
    )
    write_artifact(
        paths,
        concept_id,
        "review",
        "# Review\n\n## Assessment\nUseful conclusion.\n\n## Open questions\n- Export format?\n",
        record_revision=True,
    )
    write_artifact(
        paths, concept_id, "prompt-draft", "# Plan: Useful concept\n\nPlanning prompt.\n"
    )
    approve_prompt(paths, concept_id)
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    runner = CliRunner()

    for width in (80, 120):
        default_output = StringIO()
        monkeypatch.setattr(
            cli,
            "console",
            Console(file=default_output, width=width, force_terminal=False),
        )
        result = runner.invoke(cli.app, ["view"])
        assert result.exit_code == 0, result.output
        rendered = default_output.getvalue()
        assert "Readable view" in rendered and "approved" in rendered
        assert "Idea" in rendered and "Short excerpt." in rendered
        assert "Review" in rendered and "Useful conclusion." in rendered
        assert "Open questions" in rendered and "Export format?" in rendered
        assert "Source review" in rendered and "Source revision unavailable" in rendered
        assert "Planning" in rendered and "✓ Approved: Plan: Useful concept" in rendered
        assert "Next" in rendered and "ready for downstream planning" in rendered
        assert "Project root" not in rendered
        assert "Concept directory" not in rendered
        assert str(paths.concepts_root) not in rendered
        assert "Captures" not in rendered
        assert "Lifecycle" not in rendered
        assert "Artifacts" not in rendered
        assert "Size" not in rendered and "Modified" not in rendered
        assert "prompt-draft" not in rendered
        assert "Complete artifact body." not in rendered
        assert max(map(len, rendered.splitlines())) <= width

        details_output = StringIO()
        monkeypatch.setattr(
            cli,
            "console",
            Console(file=details_output, width=width, force_terminal=False),
        )
        details_result = runner.invoke(cli.app, ["view", "--details"])
        assert details_result.exit_code == 0, details_result.output
        detailed = details_output.getvalue()
        assert "Details" in detailed
        compact_details = "".join(detailed.split())
        assert f"ID: {concept_id}" in detailed
        assert f"Projectroot:{tmp_path}" in compact_details
        assert f"Conceptdirectory:{paths.concept_dir(concept_id)}" in compact_details
        assert "Review source revision:" in detailed
        assert "Current HEAD:" in detailed
        assert "Lifecycle:" in detailed
        assert "Captures" in detailed and "None" in detailed
        assert "Artifacts" in detailed
        assert "idea: idea.md" in detailed
        assert "Size: 1.3 KiB" in detailed
        assert str(paths.concept_dir(concept_id) / "idea.md") not in detailed
        assert "Modified:" in detailed
        modified_line = next(line for line in detailed.splitlines() if "Modified:" in line)
        assert "." not in modified_line
        assert "prompt-draft" in detailed
        assert max(map(len, detailed.splitlines())) <= width

    full_output = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=full_output, force_terminal=False))
    full_result = runner.invoke(cli.app, ["view", "--full"])
    assert full_result.exit_code == 0, full_result.output
    full_rendered = full_output.getvalue()
    assert "Approved prompt" in full_rendered
    assert "Complete artifact body." in full_rendered
    assert "• First item." in full_rendered
    assert "print('rendered')" in full_rendered
    assert "```python" not in full_rendered
    assert "Planning prompt." in full_rendered
    assert full_rendered.count("Planning prompt.") == 1
    assert "Prompt draft" not in full_rendered
    assert "# Idea" not in full_rendered
    assert "## Details" not in full_rendered
    assert "Excerpts" not in full_rendered

    write_artifact(paths, concept_id, "prompt-draft", "# Plan: Changed\n\nChanged draft content.\n")
    changed_output = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=changed_output, force_terminal=False))
    changed_result = runner.invoke(cli.app, ["view", "--full"])
    assert changed_result.exit_code == 0, changed_result.output
    changed_rendered = changed_output.getvalue()
    assert "Draft differs from approved prompt" in changed_rendered
    assert "Approved prompt" in changed_rendered
    assert "Changed prompt draft" in changed_rendered
    assert "Planning prompt." in changed_rendered
    assert "Changed draft content." in changed_rendered


def test_full_view_shows_draft_when_no_approved_prompt_exists(tmp_path: Path, monkeypatch) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="Draft only")
    write_artifact(paths, concept_id, "prompt-draft", "# Plan: Draft only\n\nDraft body.\n")
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    output = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=output, force_terminal=False))

    result = CliRunner().invoke(cli.app, ["view", "--full"])

    assert result.exit_code == 0, result.output
    assert "Prompt draft" in output.getvalue()
    assert "Draft body." in output.getvalue()
    assert "Approved prompt" not in output.getvalue()


def test_view_omits_empty_review_and_planning_sections(tmp_path: Path, monkeypatch) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="Idea only")
    write_artifact(paths, concept_id, "idea", "# Idea\n\nA useful summary.\n")
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    output = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=output, force_terminal=False, width=80))

    result = CliRunner().invoke(cli.app, ["view"])

    assert result.exit_code == 0, result.output
    rendered = output.getvalue()
    assert "A useful summary." in rendered
    assert "Next" in rendered
    assert "Review" not in rendered
    assert "Open questions" not in rendered
    assert "Source review" not in rendered
    assert "Planning" not in rendered


def test_view_json_reports_prompt_relationship_without_removing_dossier_fields(
    tmp_path: Path, monkeypatch
) -> None:
    paths = _paths(tmp_path)
    concept_id = new_concept(paths, title="Prompt state")
    monkeypatch.setattr(cli, "load_paths", lambda _root: paths)
    runner = CliRunner()

    def prompt_status() -> dict[str, object]:
        result = runner.invoke(cli.app, ["view", "--json"])
        assert result.exit_code == 0, result.output
        return json.loads(result.output)

    dossier = prompt_status()
    assert dossier["prompt_status"] == {"status": "none", "draft_matches_approved": None}
    assert dossier["artifacts"]["idea"]["size"] is None
    assert dossier["excerpts"]["idea"] is None

    write_artifact(paths, concept_id, "prompt-draft", "# Plan: Draft\n")
    assert prompt_status()["prompt_status"] == {
        "status": "draft",
        "draft_matches_approved": None,
    }

    write_artifact(paths, concept_id, "prompt", "# Plan: Draft\n")
    assert prompt_status()["prompt_status"] == {
        "status": "approved",
        "draft_matches_approved": True,
    }

    write_artifact(paths, concept_id, "prompt-draft", "# Plan: Changed\n")
    assert prompt_status()["prompt_status"] == {
        "status": "draft-changed-after-approval",
        "draft_matches_approved": False,
    }
