from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .config import default_config_text, load_config
from .doctor import run_doctor
from .index import index_vault, search


def print_payload(payload: object, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, sort_keys=True))
        return
    if isinstance(payload, dict) and "results" in payload:
        results = payload.get("results", [])
        print(f"🔎 {payload.get('mode')} search for: {payload.get('query')}")
        if not results:
            print("No results.")
        for idx, result in enumerate(results, start=1):
            score = float(result["score"])
            print(
                f"{idx}. {result['path']} — {result['heading']} "
                f"({result['match']}, {score:.3f})"
            )
            print(f"   {result['snippet']}")
        return
    if isinstance(payload, dict) and "checks" in payload:
        print("🩺 vault-search doctor")
        for name, check in payload["checks"].items():
            icon = "✅" if check["ok"] else "❌"
            print(f"{icon} {name}: {check['message']}")
        print("\nReady." if payload["ok"] else "\nNot ready. Fix required checks above.")
        return
    print(json.dumps(payload, indent=2, sort_keys=True))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="vault-search",
        description="Local-first search and environment checks for Obsidian-style Markdown vaults.",
    )
    parser.add_argument("--version", action="version", version=f"vault-search {__version__}")
    parser.add_argument("--config", help="Path to vault-search.json")
    parser.add_argument("--vault", help="Override vault root directory")

    sub = parser.add_subparsers(dest="command", required=True)

    init_parser = sub.add_parser("init", help="Write a starter vault-search.json config")
    init_parser.add_argument("path", nargs="?", default="vault-search.json")
    init_parser.add_argument("--force", action="store_true", help="Overwrite an existing config")

    for name in ("doctor", "test"):
        doctor_parser = sub.add_parser(name, help="Check whether vault-search is ready to run")
        doctor_parser.add_argument(
            "--json",
            action="store_true",
            help="Print machine-readable JSON",
        )

    index_parser = sub.add_parser("index", help="Index Markdown/text/assets under the vault")
    index_parser.add_argument("path", nargs="?", default=".", help="Vault-relative scope")
    index_parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")

    search_parser = sub.add_parser("search", help="Search the index")
    search_parser.add_argument("query")
    search_parser.add_argument(
        "--mode",
        choices=["keyword", "semantic", "hybrid"],
        default="hybrid",
    )
    search_parser.add_argument("--limit", type=int, default=10)
    search_parser.add_argument("--json", action="store_true")

    for mode in ("keyword", "semantic", "hybrid"):
        mode_parser = sub.add_parser(mode, help=f"Run {mode} search")
        mode_parser.add_argument("query")
        mode_parser.add_argument("--limit", type=int, default=10)
        mode_parser.add_argument("--json", action="store_true")

    return parser


def run(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "init":
        target = Path(args.path)
        if target.exists() and not args.force:
            print(f"Config already exists: {target}. Use --force to overwrite.", file=sys.stderr)
            return 1
        target.write_text(default_config_text(), encoding="utf-8")
        print(f"✨ Wrote {target}")
        return 0

    try:
        config = load_config(args.config, args.vault)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2

    if args.command in {"doctor", "test"}:
        payload = run_doctor(config)
        print_payload(payload, args.json)
        return 0 if payload["ok"] else 1
    if args.command == "index":
        try:
            payload = index_vault(config, args.path)
        except (OSError, ValueError) as exc:
            if args.json:
                print_payload({"ok": False, "error": str(exc)}, True)
            else:
                print(f"Index error: {exc}", file=sys.stderr)
            return 1
        print_payload(payload, args.json)
        return 0
    if args.command == "search":
        try:
            payload = search(config, args.query, mode=args.mode, limit=args.limit)
        except (OSError, ValueError) as exc:
            if args.json:
                print_payload({"ok": False, "error": str(exc)}, True)
            else:
                print(f"Search error: {exc}", file=sys.stderr)
            return 1
        print_payload(payload, args.json)
        return 0
    if args.command in {"keyword", "semantic", "hybrid"}:
        try:
            payload = search(config, args.query, mode=args.command, limit=args.limit)
        except (OSError, ValueError) as exc:
            if args.json:
                print_payload({"ok": False, "error": str(exc)}, True)
            else:
                print(f"Search error: {exc}", file=sys.stderr)
            return 1
        print_payload(payload, args.json)
        return 0
    parser.error(f"Unsupported command: {args.command}")
    return 2


def main() -> None:
    raise SystemExit(run())


if __name__ == "__main__":
    main()
