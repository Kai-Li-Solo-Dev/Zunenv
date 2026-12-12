# zunenv

Deterministic, zero-LLM, boundary-aware static checker for environment variables and deployment config.

## What It Checks

- **Python** (`ast`): `os.getenv`, `os.environ.get`/`pop`/`setdefault`, `"VAR" in os.environ`, `os.environ[...]` (distinguishing reads from writes, resolving `from os import ...`, `import os as ...`, and local aliases like `env = os.environ`, with fail-closed `undecided` on `getattr(os, ...)` / indirect `os.environ` passing / unrecognized `getenv`/`environ` calls), and Pydantic `BaseSettings` (`env_prefix`, `Field(...)`, string & non-string aliases, `env_nested_delimiter`).
- **JS/TS**: `process.env` and `import.meta.env` dot access, literal bracket access, destructuring, writes, dynamic bracket access, and indirect/aliased references (`const env = process.env`).
- **Rust**: `env::var` / `std::env::var_os`, `env!` / `option_env!`, and dynamic calls.
- **Config**: `.env*`, `Dockerfile*` (`ENV`/`ARG` + `RUN` consumption & cross-config default conflict checks), `compose*.yml` / `compose*.yaml` (`KEY=VAL`, `KEY: VAL`, bare `- KEY` passthrough, third-party service separation, and YAML anchor/merge blind-spot reporting), and `.github/workflows/*.yml` (`${{ secrets|vars|env.* }}` + workflow/job/step `env:` blocks).

## Core Guarantees

- **MECE verdicts**: every checked variable/boundary lands in a closed set (`aligned`, `missing_declaration`, `unused_declaration`, `default_conflict`, `boundary_mismatch`, `undecided`).
- **No false clean**: dynamic lookups, unsupported files (e.g. `.sh`), unreadable files, and partial parses are surfaced explicitly in `Coverage` and prevent false clean passes.
- **Human decision ledger**: record project-specific decisions in `zunenv.decisions.json`; decisions auto-invalidate when the underlying evidence fingerprint changes.

## Install

```bash
pip install zunenv
# or run without installing:
uvx zunenv check .
```

## Usage

```bash
# Check a repository (human-readable text with file:line and blind spots)
zunenv check /path/to/repo

# CLI / library mode (allow optional env vars that have defaults)
zunenv check /path/to/repo --mode cli

# Structured JSON output for AI agents & CI
zunenv check /path/to/repo --json

# Print full inventory (always exit 0)
zunenv inventory /path/to/repo --json

# Save baseline inventory to .zunenv.json
zunenv scan /path/to/repo

# Record a human decision for a finding
zunenv decide /path/to/repo app_runtime::MY_VAR \
  --status accepted \
  --reason "Injected by Kubernetes secret"

# Clear a recorded decision
zunenv clear /path/to/repo app_runtime::MY_VAR
```

## Optional Config (`zunenv.toml`)

```toml
[zunenv]
mode = "service" # "service" (default) | "cli" | "library"
exclude_dirs = ["tmp"]
exclude_files = []
extra_external = ["MY_HOST_VAR"]

[zunenv.service_owners]
worker = "app_runtime"
```

## GitHub Actions CI

```yaml
- uses: actions/setup-python@v5
  with:
    python-version: "3.12"
- run: pip install zunenv
- run: zunenv check .
```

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
