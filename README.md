# Zunenv

**Deterministic, zero-LLM, boundary-aware static checker for environment variables and deployment config.**

`zunenv` catches missing runtime secrets, default-value conflicts across `.env` / `Dockerfile` / code, and secrets accidentally exposed to frontend build bundles (`NEXT_PUBLIC_*`, `VITE_*`) — with **zero external dependencies**, millisecond scans, and fail-closed blind-spot reporting.

---

## Install

Requires Python 3.11+ (zero third-party dependencies).

```bash
pip install zunenv
```

Or run without installing:

```bash
uvx zunenv check .
```

---

## Quick Start

```bash
# Check a repository (human-readable text with file:line and blind spots)
zunenv check /path/to/repo

# CLI / library mode (allow optional env vars that have defaults)
zunenv check /path/to/repo --mode cli

# Structured JSON output for CI pipelines & AI agents
zunenv check /path/to/repo --json

# Print full variable inventory (always exit 0)
zunenv inventory /path/to/repo --json

# Save baseline inventory to .zunenv.json (enables baseline_diff on future checks)
zunenv scan /path/to/repo
```

### Human Decision Ledger

Record intentional exceptions in `zunenv.decisions.json`. Decisions automatically turn **stale** (`exit 1`) whenever the underlying code or config evidence changes.

```bash
# Accept a finding with an audit reason
zunenv decide /path/to/repo app_runtime::MY_VAR \
  --status accepted \
  --reason "Injected by Kubernetes secret"

# Clear a recorded decision
zunenv clear /path/to/repo app_runtime::MY_VAR
```

---

## What It Checks

| Layer | Supported Syntax & Rules |
|---|---|
| **Python (`ast`)** | `os.getenv`, `os.environ.get` / `pop` / `setdefault`, `"VAR" in os.environ`, `os.environ[...]` (reads vs. writes), `from os import ...`, `import os as ...`, local aliases (`env = os.environ`), Pydantic `BaseSettings` (`env_prefix`, `Field` aliases, `env_nested_delimiter`), and fail-closed `undecided` on `getattr(os, ...)` or indirect `os.environ` passing. |
| **JS / TS** | `process.env` and `import.meta.env` dot access, literal bracket access, destructuring, writes, dynamic bracket access, and indirect/aliased references (`const env = process.env`). |
| **Rust** | `env::var` / `std::env::var_os`, `env!` / `option_env!`, and dynamic calls. |
| **Config & CI** | `.env*`, `Dockerfile*` (`ENV`/`ARG` + `RUN` consumption & cross-config default conflicts), `compose*.yml` / `compose*.yaml` (`KEY=VAL`, `KEY: VAL`, bare `- KEY` passthrough, third-party service separation, YAML anchor/merge blind spots), and `.github/workflows/*.yml` (`${{ secrets\|vars\|env.* }}` + workflow/job/step `env:` blocks). |

---

## Core Guarantees

- **MECE Verdicts** — every checked `(boundary, var)` lands in a closed 6-state set: `aligned`, `missing_declaration`, `unused_declaration`, `default_conflict`, `boundary_mismatch`, or `undecided`.
- **No False Clean** — dynamic lookups, indirect env references, unsupported files (e.g. `.sh`, `.tf`, `.go`), unreadable files, and partial parses are surfaced explicitly in `coverage` and `undecided`, preventing false `exit 0` passes.
- **Deterministic & Self-Contained** — pure static analysis (zero network calls, zero LLM calls) with identical byte-for-byte JSON output across runs.

---

## Modes & Optional Config (`zunenv.toml`)

- **`service`** *(default)* — strict deployment check: every env var read (including optional ones with defaults) must be declared in config.
- **`cli` / `library`** — allows optional reads with literal defaults (`required=False`), while still flagging required missing vars, default conflicts, boundary mismatches, and blind spots.

```toml
[zunenv]
mode = "service" # "service" (default) | "cli" | "library"
exclude_dirs = ["tmp", "examples"]
exclude_files = []
extra_external = ["MY_HOST_VAR"]

[zunenv.service_owners]
worker = "app_runtime"
```

---

## GitHub Actions CI

```yaml
- uses: actions/setup-python@v5
  with:
    python-version: "3.12"
- run: pip install zunenv
- run: zunenv check .
```

---

## Real-World Benchmarks

Measured on public open-source repositories (single cold scan, `zunenv v0.2.1`, Python 3.14, Linux x86_64, 0 crashes):

| Repository | Stack | Mode | Files | Time | Aligned | Drift | Notable Findings |
|---|---|---|---:|---:|---:|---:|---|
| `fastapi/full-stack-fastapi-template` | Python + Vite + Docker + CI | `service` | 174 | 96 ms | 42 | 9 | 3 real `default_conflict` (`SMTP_PORT`, `SMTP_TLS`, `VITE_API_URL`) |
| `t3-oss/create-t3-app` | Next.js / TypeScript | `service` | 190 | 44 ms | 19 | 13 | `boundary_mismatch` on `PUBLIC_GITHUB_TOKEN` |
| `docker/awesome-compose` | Multi-service Docker Compose | `service` | 155 | 28 ms | 29 | 9 | 16 third-party services aligned; 2 `default_conflict` |
| `expressjs/express` | Node.js / JS | `library` | 147 | 126 ms | 3 | 0 | Clean pass (`exit 0`, 0 blind spots) |
| `fastapi/sqlmodel` | Python | `library` | 353 | 396 ms | 43 | 2 | 2 missing vars in `scripts/deploy_docs_status.py` |
| `tokio-rs/axum` | Rust | `library` | 317 | 91 ms | 16 | 2 | 0 blind spots, 0 undecided |
| `BurntSushi/ripgrep` | Rust CLI | `cli` | 108 | 107 ms | 27 | 0 | 0 drift (`cli` mode filters optional knobs) |
| `Textualize/textual` | Python TUI | `library` | 993 | 1.99 s | 9 | 0 | Detects indirect `dict(os.environ)` copy |

---

## Built with Zunft

All 9 core units (1,572+ unit cases) were engineered and verified through the [Zunft](https://github.com/Kai-Li-Solo-Dev/Zunft) fail-closed engineering harness.

## License

Apache-2.0 — see [LICENSE](LICENSE) for details.
