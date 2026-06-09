# 🔎 vault-search

**Local-first search, indexing, and environment checks for Obsidian-style Markdown vaults.**

`vault-search` gives humans and AI agents a clean command-line layer over a folder of Markdown notes. It indexes your vault locally, searches it quickly, and includes a built-in 🩺 `doctor` command so you can verify the environment before asking an agent to depend on it.

> No hosted service required. No default telemetry. No private paths baked in. Your vault stays on your machine.

---

## 🌟 Why use vault-search?

Markdown vaults are great for humans. Agents need something more operational: repeatable commands, machine-readable output, and a reliable way to know whether the local environment is ready.

`vault-search` turns an Obsidian-style vault into a small local knowledge system:

| Benefit | What you get |
|---|---|
| 🔎 **Keyword search** | Fast exact-ish lookup over Markdown/text using local SQLite FTS. Great for names, IDs, titles, tags, and known phrases. |
| 🧠 **Semantic-ish search** | Local hash-vector search that works without an API key. Great for “I don’t remember the exact words” queries. |
| 🧬 **Hybrid search** | Keyword + local semantic scoring together, usually the best default for agent workflows. |
| 🩺 **Doctor/test checks** | One command tells you whether Python, the vault path, index directory, Obsidian CLI, and configured env vars are ready. |
| 🤖 **Agent-friendly JSON** | Every important workflow supports `--json`, so tools like Hermes, Claude Code, Codex, shell scripts, or cron jobs can consume it safely. |
| 🛡️ **Safe local defaults** | Indexes stay local, secrets are never printed, and private/runtime directories are excluded by default. |

---

## ✨ What it does

- 📚 **Indexes Markdown/text vaults** into a local SQLite FTS database
- 🔎 **Searches by keyword, semantic-ish local hashing, or hybrid mode**
- 🩺 **Runs `doctor` / `test` checks** for vault path, index writability, Python version, CLI availability, and expected environment variables
- 🧰 **Works as a human CLI or agent tool** with stable `--json` output
- 🗂️ **Understands Obsidian-style vaults** while staying filesystem-first
- 🛡️ **Avoids private app/runtime folders by default** like `.obsidian/`, `.git/`, `.vault-search/`, `.venv/`, `node_modules/`, and `*.nosync/`

---

## ✅ Prerequisites

### Required

- 🐍 **Python 3.11+**
- 📦 **uv** for the easiest install/run workflow
- 🗂️ **A local Markdown or Obsidian-style vault folder**

### Full recommended stack

For the full Obsidian + provider-backed workflow this project is designed around, you will want:

- 🪨 **Obsidian desktop app** for the human-facing vault experience
- 🧰 **Obsidian CLI on PATH** as `obsidian` for Obsidian-aware automation checks
- 🧭 **Voyage AI API key** for high-quality embedding workflows: `VOYAGE_API_KEY`
- 🤖 **OpenAI API key** for OpenAI embeddings or LLM-assisted workflows: `OPENAI_API_KEY`

`vault-search` is filesystem-first, so the current release can still index and search locally without the Obsidian CLI or API keys. The `doctor` command reports what is available and what is missing.

### Provider keys

Configure provider keys as environment variables and let `doctor` verify them without printing values:

| Env var | Use |
|---|---|
| `VOYAGE_API_KEY` | Voyage AI embeddings / semantic search provider workflows |
| `OPENAI_API_KEY` | OpenAI embeddings or LLM-assisted workflows |

Example:

```bash
export VOYAGE_API_KEY="..."
export OPENAI_API_KEY="..."
vault-search doctor --json
```

`doctor` only reports whether those variables are present. It never prints secret values.

---

## 🚀 Quick start

### 1. Install from source

```bash
git clone https://github.com/davideasaf/vault-search.git
cd vault-search
uv tool install .
```

Or run directly without installing:

```bash
uv run vault-search --help
```

### 2. Create a config

From the root of your vault:

```bash
vault-search init
```

This writes a generic `vault-search.json`:

```json
{
  "vault_root": ".",
  "index_dir": ".vault-search",
  "exclude_globs": [
    ".git/**",
    "**/.git/**",
    ".obsidian/**",
    "**/.obsidian/**",
    ".vault-search/**",
    "**/.vault-search/**",
    ".venv/**",
    "**/.venv/**",
    "node_modules/**",
    "**/node_modules/**",
    "*.nosync/**",
    "**/*.nosync/**"
  ],
  "env": {
    "required": [],
    "optional": ["VOYAGE_API_KEY", "OPENAI_API_KEY"]
  }
}
```

### 3. Check your setup 🩺

```bash
vault-search doctor
```

Machine-readable output for agents:

```bash
vault-search doctor --json
```

`test` is an alias for `doctor`:

```bash
vault-search test --json
```

### 4. Index your vault

```bash
vault-search index .
```

### 5. Search it

```bash
vault-search keyword "meeting notes"
vault-search semantic "what did I decide about garden planning"
vault-search hybrid "receipt reimbursement proof"
```

JSON mode:

```bash
vault-search hybrid "travel checklist" --json
```

---

## 🧠 Why this exists

Obsidian and Markdown vaults are excellent human knowledge bases, but agents need a stable operational layer:

- predictable commands
- local indexes
- JSON output
- environment checks
- safe defaults
- no hardcoded personal paths

`vault-search` is that layer: a small, boring, inspectable CLI that makes a folder of notes searchable and agent-operable.

---

## 🩺 Doctor checks

`vault-search doctor` verifies:

| Check | Purpose |
|---|---|
| Python | Confirms Python `>=3.11` |
| Vault root | Confirms the vault folder exists |
| Index dir | Confirms the local index directory can be written |
| SQLite | Confirms built-in SQLite support is available |
| Obsidian CLI | Reports whether `obsidian` is on PATH; optional |
| Required env vars | Confirms required variables are set, without printing values |
| Optional env vars | Reports presence/absence, without printing values |

Example config for required provider keys:

```json
{
  "vault_root": ".",
  "index_dir": ".vault-search",
  "env": {
    "required": ["VOYAGE_API_KEY"],
    "optional": ["OPENAI_API_KEY"]
  }
}
```

Secrets are never printed. The doctor only reports whether variables are present.

---

## 🧰 CLI reference

```bash
vault-search init [path] [--force]
vault-search doctor [--json]
vault-search test [--json]
vault-search index [path] [--json]
vault-search search "query" --mode keyword|semantic|hybrid [--limit 10] [--json]
vault-search keyword "query" [--limit 10] [--json]
vault-search semantic "query" [--limit 10] [--json]
vault-search hybrid "query" [--limit 10] [--json]
```

Global options:

```bash
vault-search --config path/to/vault-search.json ...
vault-search --vault path/to/vault ...
```

---

## 🛡️ Privacy and safety

This repository is intentionally generic:

- ✅ No personal vault paths
- ✅ No private eval cases
- ✅ No embedded API keys
- ✅ No default network calls
- ✅ No telemetry
- ✅ No dependency on a hosted service
- ✅ All indexes are written locally under `.vault-search/` by default
- ✅ Secrets are checked by name/presence only, never printed

Before publishing releases, the project is checked with tests, linting, and simple secret/path scans.

---

## 🗺️ Roadmap

Likely next steps:

- richer Obsidian wikilink/backlink indexing
- optional PDF text extraction
- optional OCR providers
- pluggable embedding providers, including Voyage and OpenAI
- review queues for AI-generated asset enrichment
- richer eval fixtures using synthetic demo vaults

---

## 🤝 Contributing

Issues and PRs are welcome. Please keep fixtures synthetic and avoid committing real vault content, absolute personal paths, secrets, or private documents.

Run locally:

```bash
uv run pytest -q
uv run ruff check .
```

---

## 📄 License

MIT
