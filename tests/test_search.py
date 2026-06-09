from __future__ import annotations

import json
from pathlib import Path

from vault_search.cli import run


def test_index_and_keyword_search_markdown_vault(tmp_path: Path, capsys) -> None:
    (tmp_path / "notes").mkdir()
    (tmp_path / "notes" / "Bread.md").write_text(
        "# Sourdough Bread\n\nFeed the starter and bake the loaf.",
        encoding="utf-8",
    )
    (tmp_path / "notes" / "Soup.md").write_text(
        "# Tomato Soup\n\nSimmer tomatoes with basil.",
        encoding="utf-8",
    )

    assert run(["--vault", str(tmp_path), "index", ".", "--json"]) == 0
    index_payload = json.loads(capsys.readouterr().out)
    assert index_payload["indexed_files"] == 2

    assert run(["--vault", str(tmp_path), "keyword", "starter", "--json"]) == 0
    search_payload = json.loads(capsys.readouterr().out)
    assert search_payload["query"] == "starter"
    assert search_payload["results"][0]["path"] == "notes/Bread.md"
    assert search_payload["results"][0]["heading"] == "Sourdough Bread"


def test_default_excludes_private_runtime_dirs(tmp_path: Path, capsys) -> None:
    (tmp_path / ".obsidian").mkdir()
    (tmp_path / ".obsidian" / "workspace.json").write_text(
        "secret-ish app state",
        encoding="utf-8",
    )
    for dirname in (".venv", "node_modules", "cache.nosync"):
        (tmp_path / dirname).mkdir()
        (tmp_path / dirname / "secret.md").write_text(
            "# Secret\n\nprivate runtime path",
            encoding="utf-8",
        )
    (tmp_path / "Public.md").write_text("# Public\n\nshareable content", encoding="utf-8")

    assert run(["--vault", str(tmp_path), "index", ".", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)

    assert payload["indexed_files"] == 1
    assert payload["skipped_files"] >= 4

    assert run(["--vault", str(tmp_path), "keyword", "private runtime path", "--json"]) == 0
    search_payload = json.loads(capsys.readouterr().out)
    assert search_payload["results"] == []


def test_default_excludes_nested_private_runtime_dirs(tmp_path: Path, capsys) -> None:
    nested = tmp_path / "nested"
    nested.mkdir()
    for dirname in (".git", ".obsidian", ".vault-search", ".venv", "node_modules"):
        (nested / dirname).mkdir()
        (nested / dirname / "secret.md").write_text(
            "# Secret\n\nnested private runtime path",
            encoding="utf-8",
        )
    (nested / "Public.md").write_text("# Public\n\nvisible content", encoding="utf-8")

    assert run(["--vault", str(tmp_path), "index", ".", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)

    assert payload["indexed_files"] == 1
    assert run(["--vault", str(tmp_path), "keyword", "runtime", "--json"]) == 0
    search_payload = json.loads(capsys.readouterr().out)
    assert search_payload["results"] == []


def test_index_scope_must_stay_inside_vault(tmp_path: Path, capsys) -> None:
    code = run(["--vault", str(tmp_path), "index", "..", "--json"])

    assert code != 0


def test_hybrid_search_works_without_external_services(tmp_path: Path, capsys) -> None:
    (tmp_path / "Garden.md").write_text("# Garden\n\nPlant carrots and lettuce.", encoding="utf-8")
    (tmp_path / "Music.md").write_text("# Music\n\nPractice scales and rhythm.", encoding="utf-8")

    assert run(["--vault", str(tmp_path), "index", ".", "--json"]) == 0
    capsys.readouterr()

    assert run(["--vault", str(tmp_path), "hybrid", "carrot planting", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)

    assert payload["mode"] == "hybrid"
    assert payload["results"]
    assert payload["results"][0]["path"] == "Garden.md"
