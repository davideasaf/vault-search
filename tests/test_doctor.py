from __future__ import annotations

import json
from pathlib import Path

from vault_search.cli import run


def test_doctor_succeeds_for_existing_vault(tmp_path: Path, capsys) -> None:
    config = tmp_path / "vault-search.json"
    config.write_text(
        json.dumps({"vault_root": str(tmp_path), "index_dir": str(tmp_path / ".vault-search")}),
        encoding="utf-8",
    )

    code = run(["--config", str(config), "doctor", "--json"])

    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["checks"]["vault_root"]["ok"] is True
    assert payload["checks"]["index_dir"]["ok"] is True


def test_doctor_fails_when_required_env_missing(tmp_path: Path, capsys) -> None:
    config = tmp_path / "vault-search.json"
    config.write_text(
        json.dumps(
            {
                "vault_root": str(tmp_path),
                "index_dir": str(tmp_path / ".vault-search"),
                "env": {"required": ["VAULT_SEARCH_TEST_REQUIRED_SECRET"]},
            }
        ),
        encoding="utf-8",
    )

    code = run(["--config", str(config), "doctor", "--json"])

    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["checks"]["env:VAULT_SEARCH_TEST_REQUIRED_SECRET"]["ok"] is False
    assert "value" not in payload["checks"]["env:VAULT_SEARCH_TEST_REQUIRED_SECRET"]


def test_test_alias_runs_doctor(tmp_path: Path, capsys) -> None:
    code = run(["--vault", str(tmp_path), "test", "--json"])

    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["command"] == "doctor"
