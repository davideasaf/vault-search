from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_EXCLUDES = [
    ".git/**",
    "**/.git/**",
    ".hg/**",
    "**/.hg/**",
    ".svn/**",
    "**/.svn/**",
    ".obsidian/**",
    "**/.obsidian/**",
    ".trash/**",
    "**/.trash/**",
    ".vault-search/**",
    "**/.vault-search/**",
    ".venv/**",
    "node_modules/**",
    "__pycache__/**",
    "*.nosync/**",
    "**/*.nosync/**",
    "**/.DS_Store",
    "**/node_modules/**",
    "**/.venv/**",
    "**/__pycache__/**",
]


@dataclass(frozen=True)
class VaultConfig:
    vault_root: Path
    index_dir: Path
    exclude_globs: list[str] = field(default_factory=lambda: list(DEFAULT_EXCLUDES))
    required_env: list[str] = field(default_factory=list)
    optional_env: list[str] = field(default_factory=list)


def _as_path(value: str | Path, *, base: Path | None = None) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute() and base is not None:
        path = base / path
    return path.resolve()


def load_config(
    config_path: str | Path | None = None,
    vault_override: str | Path | None = None,
) -> VaultConfig:
    raw: dict[str, Any] = {}
    config_base = Path.cwd()
    if config_path:
        cfg = Path(config_path).expanduser().resolve()
        if not cfg.exists():
            raise FileNotFoundError(f"Config file not found: {cfg}")
        raw = json.loads(cfg.read_text(encoding="utf-8"))
        config_base = cfg.parent

    vault_root = _as_path(vault_override or raw.get("vault_root") or ".", base=config_base)
    index_dir = _as_path(raw.get("index_dir") or ".vault-search", base=vault_root)
    exclude_globs = list(DEFAULT_EXCLUDES)
    for pattern in raw.get("exclude_globs", []):
        if pattern not in exclude_globs:
            exclude_globs.append(str(pattern))

    env_cfg = raw.get("env", {}) or {}
    required_env = [str(name) for name in env_cfg.get("required", [])]
    optional_env = [str(name) for name in env_cfg.get("optional", [])]

    semantic = raw.get("semantic", {}) or {}
    provider = semantic.get("provider") or semantic.get("default_provider")
    providers = semantic.get("providers", {}) or {}
    if provider and provider in providers:
        env_key = providers[provider].get("env_key")
        if env_key and env_key not in optional_env and env_key not in required_env:
            optional_env.append(str(env_key))

    return VaultConfig(
        vault_root=vault_root,
        index_dir=index_dir,
        exclude_globs=exclude_globs,
        required_env=required_env,
        optional_env=optional_env,
    )


def default_config_text() -> str:
    return json.dumps(
        {
            "vault_root": ".",
            "index_dir": ".vault-search",
            "exclude_globs": DEFAULT_EXCLUDES,
            "env": {
                "required": [],
                "optional": ["VOYAGE_API_KEY", "OPENAI_API_KEY"],
            },
            "semantic": {
                "provider": "local",
                "providers": {
                    "local": {"model": "local-hash-v1"},
                    "voyage": {"env_key": "VOYAGE_API_KEY", "model": "voyage-3.5"},
                    "openai": {"env_key": "OPENAI_API_KEY", "model": "text-embedding-3-small"},
                },
            },
        },
        indent=2,
    ) + "\n"
