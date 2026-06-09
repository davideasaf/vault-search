from __future__ import annotations

import os
import platform
import shutil
import sys
import tempfile
from pathlib import Path

from .config import VaultConfig


def _check(ok: bool, message: str, **details: object) -> dict[str, object]:
    payload: dict[str, object] = {"ok": ok, "message": message}
    payload.update(details)
    return payload


def run_doctor(config: VaultConfig) -> dict[str, object]:
    checks: dict[str, dict[str, object]] = {}
    checks["python"] = _check(
        sys.version_info >= (3, 11),
        f"Python {platform.python_version()} detected",
        required=">=3.11",
    )

    checks["vault_root"] = _check(
        config.vault_root.exists() and config.vault_root.is_dir(),
        "Vault root exists" if config.vault_root.exists() else "Vault root does not exist",
        path=str(config.vault_root),
    )

    try:
        config.index_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            dir=config.index_dir,
            prefix="doctor-",
            delete=False,
        ) as fh:
            fh.write(b"ok")
            temp_path = Path(fh.name)
        temp_path.unlink(missing_ok=True)
        index_ok = True
        index_msg = "Index directory is writable"
    except OSError as exc:
        index_ok = False
        index_msg = f"Index directory is not writable: {exc}"
    checks["index_dir"] = _check(index_ok, index_msg, path=str(config.index_dir))

    checks["sqlite"] = _check(True, "SQLite is provided by the Python standard library")
    obsidian_found = shutil.which("obsidian") is not None
    checks["obsidian_cli"] = _check(
        obsidian_found,
        "Obsidian CLI found"
        if obsidian_found
        else "Obsidian CLI not found; filesystem mode still works",
        required=False,
    )

    for name in config.required_env:
        present = bool(os.environ.get(name))
        checks[f"env:{name}"] = _check(
            present,
            "Required environment variable is set"
            if present
            else "Required environment variable is missing",
            required=True,
        )
    for name in config.optional_env:
        present = bool(os.environ.get(name))
        checks[f"env:{name}"] = _check(
            True,
            "Optional environment variable is set"
            if present
            else "Optional environment variable is not set",
            required=False,
            present=present,
        )

    ok = all(
        bool(check["ok"])
        for check in checks.values()
        if check.get("required", True) is not False
    )
    return {"ok": ok, "command": "doctor", "checks": checks}
