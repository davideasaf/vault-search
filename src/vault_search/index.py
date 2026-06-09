from __future__ import annotations

import fnmatch
import hashlib
import math
import re
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from .config import VaultConfig

WORD_RE = re.compile(r"[\w'-]+", re.UNICODE)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
ASSET_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".tif", ".tiff"}


@dataclass(frozen=True)
class Chunk:
    path: str
    heading: str
    text: str
    sha256: str


def relative_path(path: Path, root: Path) -> str:
    return path.resolve().relative_to(root.resolve()).as_posix()


def is_excluded(rel_path: str, exclude_globs: Iterable[str]) -> bool:
    normalized = rel_path.replace("\\", "/").strip("/")
    return any(fnmatch.fnmatch(normalized, pattern) for pattern in exclude_globs)


def iter_vault_files(config: VaultConfig) -> tuple[list[Path], int]:
    files: list[Path] = []
    skipped = 0
    for path in config.vault_root.rglob("*"):
        if not path.is_file():
            continue
        rel = relative_path(path, config.vault_root)
        if is_excluded(rel, config.exclude_globs):
            skipped += 1
            continue
        if path.suffix.lower() in TEXT_SUFFIXES | ASSET_SUFFIXES:
            files.append(path)
        else:
            skipped += 1
    files.sort(key=lambda item: relative_path(item, config.vault_root))
    return files, skipped


def read_text_lossy(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def chunk_markdown(path: Path, root: Path) -> list[Chunk]:
    text = read_text_lossy(path)
    rel = relative_path(path, root)
    chunks: list[Chunk] = []
    current_heading = path.stem
    buffer: list[str] = []

    def flush() -> None:
        body = "\n".join(buffer).strip()
        if not body:
            return
        digest_input = f"{rel}\n{current_heading}\n{body}".encode()
        digest = hashlib.sha256(digest_input).hexdigest()
        chunks.append(Chunk(path=rel, heading=current_heading, text=body, sha256=digest))

    for line in text.splitlines():
        match = HEADING_RE.match(line)
        if match:
            flush()
            current_heading = match.group(2).strip()
            buffer = [line]
        else:
            buffer.append(line)
    flush()

    if not chunks and text.strip():
        digest = hashlib.sha256((rel + "\n" + text).encode()).hexdigest()
        chunks.append(Chunk(path=rel, heading=path.stem, text=text.strip(), sha256=digest))
    return chunks


def chunk_asset(path: Path, root: Path) -> Chunk:
    rel = relative_path(path, root)
    stat = path.stat()
    text = f"Asset file: {rel}\nSuffix: {path.suffix.lower()}\nSize bytes: {stat.st_size}"
    digest = hashlib.sha256((rel + "\n" + text).encode()).hexdigest()
    return Chunk(path=rel, heading=path.stem, text=text, sha256=digest)


def open_db(config: VaultConfig) -> sqlite3.Connection:
    config.index_dir.mkdir(parents=True, exist_ok=True)
    db_path = config.index_dir / "vault-search.sqlite3"
    con = sqlite3.connect(db_path)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS chunks "
        "USING fts5(path, heading, text, sha256 UNINDEXED)"
    )
    con.execute(
        "CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
    )
    return con


def resolve_scope(config: VaultConfig, scope: str) -> Path:
    scope_root = (config.vault_root / scope).resolve() if scope != "." else config.vault_root
    try:
        scope_root.relative_to(config.vault_root.resolve())
    except ValueError as exc:
        raise ValueError(f"Scope must stay inside vault root: {scope}") from exc
    return scope_root


def index_vault(config: VaultConfig, scope: str = ".") -> dict[str, int | str]:
    if not config.vault_root.exists():
        raise FileNotFoundError(f"Vault root not found: {config.vault_root}")
    con = open_db(config)
    try:
        con.execute("DELETE FROM chunks")
        scope_root = resolve_scope(config, scope)
        files, skipped = iter_vault_files(config)
        chunks: list[Chunk] = []
        for path in files:
            try:
                path.resolve().relative_to(scope_root)
            except ValueError:
                continue
            if path.suffix.lower() in TEXT_SUFFIXES:
                chunks.extend(chunk_markdown(path, config.vault_root))
            elif path.suffix.lower() in ASSET_SUFFIXES:
                chunks.append(chunk_asset(path, config.vault_root))
        con.executemany(
            "INSERT INTO chunks(path, heading, text, sha256) VALUES (?, ?, ?, ?)",
            [(chunk.path, chunk.heading, chunk.text, chunk.sha256) for chunk in chunks],
        )
        con.execute("INSERT OR REPLACE INTO metadata(key, value) VALUES ('schema_version', '1')")
        con.commit()
        return {
            "vault_root": str(config.vault_root),
            "index_dir": str(config.index_dir),
            "indexed_files": len({chunk.path for chunk in chunks}),
            "indexed_chunks": len(chunks),
            "skipped_files": skipped,
        }
    finally:
        con.close()


def _snippet(text: str, query: str) -> str:
    lowered = text.lower()
    terms = [term.lower() for term in WORD_RE.findall(query)]
    positions = [lowered.find(term) for term in terms if lowered.find(term) >= 0]
    start = max(min(positions) - 80, 0) if positions else 0
    snippet = text[start : start + 240].replace("\n", " ")
    return snippet.strip()


def _local_vector(text: str, dimensions: int = 256) -> list[float]:
    vector = [0.0] * dimensions
    tokens = [token.lower() for token in WORD_RE.findall(text) if len(token) > 1]
    for token in tokens:
        digest = hashlib.blake2b(token.encode(), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "big") % dimensions
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vector[bucket] += sign
    norm = math.sqrt(sum(value * value for value in vector)) or 1.0
    return [value / norm for value in vector]


def _cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


def _rows(config: VaultConfig) -> list[dict[str, str]]:
    con = open_db(config)
    try:
        return [
            {"path": row[0], "heading": row[1], "text": row[2], "sha256": row[3]}
            for row in con.execute("SELECT path, heading, text, sha256 FROM chunks")
        ]
    finally:
        con.close()


def search(
    config: VaultConfig,
    query: str,
    mode: str = "keyword",
    limit: int = 10,
) -> dict[str, object]:
    if mode not in {"keyword", "semantic", "hybrid"}:
        raise ValueError(f"Unsupported search mode: {mode}")
    results: list[dict[str, object]] = []

    if mode in {"keyword", "hybrid"}:
        con = open_db(config)
        try:
            safe_query = " OR ".join(WORD_RE.findall(query)) or query
            try:
                rows = con.execute(
                    "SELECT path, heading, text, sha256, bm25(chunks) AS score FROM chunks "
                    "WHERE chunks MATCH ? ORDER BY score LIMIT ?",
                    (safe_query, max(limit * 3, limit)),
                ).fetchall()
            except sqlite3.OperationalError:
                rows = []
            for path, heading, text, sha256, score in rows:
                results.append(
                    {
                        "path": path,
                        "heading": heading,
                        "snippet": _snippet(text, query),
                        "score": float(-score),
                        "match": "keyword",
                        "sha256": sha256,
                    }
                )
        finally:
            con.close()

    if mode in {"semantic", "hybrid"}:
        query_vec = _local_vector(query)
        semantic_rows = []
        for row in _rows(config):
            score = _cosine(query_vec, _local_vector(row["heading"] + "\n" + row["text"]))
            semantic_rows.append((score, row))
        semantic_rows.sort(key=lambda item: item[0], reverse=True)
        for score, row in semantic_rows[: max(limit * 3, limit)]:
            results.append(
                {
                    "path": row["path"],
                    "heading": row["heading"],
                    "snippet": _snippet(row["text"], query),
                    "score": float(score),
                    "match": "semantic",
                    "sha256": row["sha256"],
                }
            )

    deduped: dict[tuple[str, str], dict[str, object]] = {}
    for result in results:
        key = (str(result["path"]), str(result["heading"]))
        existing = deduped.get(key)
        if not existing or float(result["score"]) > float(existing["score"]):
            deduped[key] = result
        elif existing and result["match"] not in str(existing["match"]):
            existing["match"] = f"{existing['match']}+{result['match']}"
    ordered = sorted(deduped.values(), key=lambda item: float(item["score"]), reverse=True)[:limit]
    return {"query": query, "mode": mode, "limit": limit, "results": ordered}
