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
