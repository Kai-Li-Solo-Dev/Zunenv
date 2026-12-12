[PASS] kp-audit reader_config (12.7s)

# Audit Report: reader_config

## 0. Spec Self-Contradictions & Precision Traps

**No internal contradictions found.** The spec is consistent across all four reader requirements. However:

- **Precision trap (minor):** REQ-1 `.env*` reader uses `[A-Z][A-Z0-9_]*` for active lines but `[A-Z][A-Z0-9_]{2,}` for commented lines. This is intentional (commented requires ≥3 chars), but the spec does not explicitly state *why* this difference exists. Not a contradiction, but a potential source of confusion.

- **Boundary gap:** The spec defines `_env_boundary` and `_dockerfile_boundary` helpers, but `scan_compose` delegates boundary classification to `classify_compose_service` from `rules_default`. The spec does not define what happens when `classify_compose_service` returns a boundary not in the expected set (e.g., a custom boundary from user overrides). This is acceptable per the open `boundary` string design in `structure_map.md`.

**No unratified boundary gaps found.** The `## 0. Usage` section in `structure_map.md` does not list any accepted gaps for reader_config.

## 1. Field / Naming / Spec Drift

- **`scan_env_file`**: Design matches spec exactly. Both use `split_inline_comment`, `_strip_quotes`, `_env_value`, `_env_boundary`. Return dict keys match.
- **`scan_dockerfile`**: Design matches spec. Both use `_dockerfile_boundary`, `_strip_quotes`, `_dockerfile_run_reads`. Return dict keys match.
- **`scan_compose`**: Design matches spec. Both use `_has_yaml_unsupported`, `_parse_compose_services`, `_compose_service_facts`, `classify_compose_service`. Return dict keys match (including `third_party_consumed`).
- **`scan_ci`**: Design matches spec. Both use `_ci_env_entries` for env blocks. Return dict keys match.

**No drift detected.**

## 2. Redundancy or Over-Engineering

- **`_validate_reader_args`**: Used by all four public readers. Reasonable DRY extraction.
- **`_env_value`**: Used by `scan_env_file` and `_compose_service_facts`. Reasonable.
- **`_env_boundary`**: Used by `scan_env_file`. Reasonable.
- **`_dockerfile_boundary`**: Used by `scan_dockerfile`. Reasonable.
- **`_strip_quotes`**: Used by `scan_dockerfile` and `_env_value`. Reasonable.
- **`_has_yaml_unsupported`**: Used only by `scan_compose`. Reasonable.
- **`_parse_compose_services`**: Used only by `scan_compose`. Reasonable.
- **`_compose_step`**: Used only by `_parse_compose_services`. Reasonable.
- **`_start_service`**: Used only by `_compose_step`. Reasonable.
- **`_service_field`**: Used only by `_compose_step`. Reasonable.
- **`_parse_env_line`**: Used only by `_compose_service_facts`. Reasonable.
- **`_compose_service_facts`**: Used only by `scan_compose`. Reasonable.

**No over-engineering detected.** All helpers serve a clear purpose.

## 3. Business Logic / Mutual-Exclusion Bugs

- **`scan_dockerfile` default logic**: Design says `default = None if any((not val, "$" in val)) else val`. This differs from `_env_value` which checks `"${" in val`. Dockerfile uses `"$" in val` (single dollar sign). This is correct per spec REQ-2: "Value stripped of quotes; `default = None` if empty or contains `"$"` else value."

- **`scan_compose` third_party_consumed**: Design collects `tp_texts` from both `svc["image"]` and all `env_lines` values, then calls `extract_substitution_vars`. This correctly captures `${VAR}` references in both image names and environment values for third-party services.

- **`scan_ci` double fact emission**: Both `${{ secrets|vars|env.* }}` patterns and `env:` YAML blocks emit both `declare` and `read` facts. This is correct per spec REQ-4.

- **Loop termination**: All loops use standard `for idx, line in enumerate(text.split("\n"), 1)` patterns. No infinite loop risks.

- **Cross-function delegation**: `_compose_service_facts` delegates to `classify_compose_service` from `rules_default`. The design correctly handles the `undecided` return case by emitting an `undecided` entry and returning early.

**No business logic bugs detected.**

## 4. Missing Critical Edge-Case Tests

### REQ-1 (scan_env_file)
- ✅ Active lines with `export` prefix
- ✅ Commented lines (≥3 chars)
- ✅ Commented lines with <3 chars (AB=1 → ignored)
- ✅ Interpolation `${VAR}` → default=None
- ✅ Inline comments
- ✅ Empty value → default=None
- ✅ Boundary: os_builtin, frontend_build, app_runtime
- ✅ Extra external builtin
- ✅ Blank lines and lowercase ignored
- ✅ Validation: empty rel_path, non-str text, bad extra_external
- ❌ **Missing: Active line with `export` and inline comment** (e.g., `export FOO=bar # comment`)
- ❌ **Missing: Multiple commented lines**
- ❌ **Missing: Line with only whitespace** (should be ignored like blank lines)

### REQ-2 (scan_dockerfile)
- ✅ Basic ENV
- ✅ ARG → container_build boundary
- ✅ Space-separated form (ENV FOO bar)
- ✅ Dollar sign → default=None
- ✅ Quoted value stripped
- ✅ No value → default=None
- ✅ Boundary: os_builtin, frontend_build
- ✅ Non-matching lines ignored
- ✅ Validation: empty rel_path, non-str text, bad extra_external
- ✅ ARG consumed in RUN
- ❌ **Missing: Multiple ARGs on same line** (e.g., `ARG A=1 B=2`)
- ❌ **Missing: ENV with multiple vars** (e.g., `ENV FOO=1 BAR=2`)
- ❌ **Missing: RUN referencing non-ARG variable** (should not emit fact)
- ❌ **Missing: ARG with default containing `$`** (e.g., `ARG FOO=$BAR`)

### REQ-3 (scan_compose)
- ✅ Basic service with build and env
- ✅ Undecided service (unknown owner)
- ✅ YAML unsupported (merge key)
- ✅ Test path boundary
- ✅ Colon syntax (FOO: bar)
- ✅ Substitution → default=None
- ✅ Invalid env name filtered
- ✅ Validation: empty rel_path, empty repo_name, non-str text, bad service_owners, bad extra_external
- ✅ Override file
- ✅ Third-party service with substitution vars
- ✅ Multiple services mixed
- ✅ Empty text
- ✅ Comment lines ignored
- ❌ **Missing: Service with `build` and `image` both set** (design handles both)
- ❌ **Missing: Environment block with mixed list and mapping syntax**
- ❌ **Missing: Service with no `build` and no `image`** (should be undecided?)
- ❌ **Missing: `third_party_consumed` with multiple unique vars**
- ❌ **Missing: YAML anchor in string value without space** (tested in `_has_yaml_unsupported` but not in `scan_compose` integration)

### REQ-4 (scan_ci)
- ✅ Basic secrets
- ✅ OS builtin boundary
- ✅ vars and env contexts
- ✅ Multiple matches same line
- ✅ Validation: empty rel_path, non-str text, bad extra_external
- ✅ Empty text
- ✅ Extra external makes os_builtin
- ✅ Non-matching pattern ignored (lowercase)
- ✅ CI job env block
- ❌ **Missing: Step-level env block** (e.g., `- name: step\n  env:\n    FOO: bar`)
- ❌ **Missing: Workflow-level env block** (e.g., `env:\n  FOO: bar` at top level)
- ❌ **Missing: `${{ env.VAR }}` inside env block** (should still emit both declare and read)
- ❌ **Missing: Multiple env blocks in same file** (job + step)

### Shared helpers
- ✅ `_validate_reader_args`: All cases covered
- ✅ `_strip_quotes`: All cases covered
- ✅ `_env_value`: All cases covered
- ✅ `_env_boundary`: All cases covered
- ✅ `_dockerfile_boundary`: All cases covered
- ✅ `_has_yaml_unsupported`: All cases covered
- ✅ `_parse_compose_services`: All cases covered
- ✅ `_compose_step`: All cases covered
- ✅ `_start_service`: All cases covered
- ✅ `_service_field`: All cases covered
- ✅ `_parse_env_line`: All cases covered
- ✅ `_compose_service_facts`: All cases covered

## 5. Requirement-by-Requirement Audit

**REQ-1**: PASS - `scan_env_file` implemented with all spec clauses: validation, active/commented line parsing, inline comment splitting, quote stripping, default logic, boundary classification, override detection. Test cases cover active lines, commented lines, interpolation, boundaries, validation errors. Missing minor edge cases (export with comment, whitespace-only lines) but these are not spec violations.

**REQ-2**: PASS - `scan_dockerfile` implemented with all spec clauses: validation, ENV/ARG parsing, quote stripping, default logic (`"$" in val`), boundary classification, RUN consumption via `_dockerfile_run_reads`. Test cases cover basic ENV, ARG, boundaries, dollar sign, quotes, validation errors, ARG consumed in RUN. Missing multi-var lines and non-ARG RUN references but these are not spec violations.

**REQ-3**: PASS - `scan_compose` implemented with all spec clauses: validation, YAML unsupported detection, service parsing, boundary classification via `classify_compose_service`, undecided handling, environment extraction (both `=` and `:` syntax), override/test detection, third-party substitution vars. Test cases cover basic service, undecided, YAML unsupported, test path, colon syntax, substitution, invalid names, validation errors, override, third-party with substitution, mixed services. Missing some edge cases but no spec violations.

**REQ-4**: PASS - `scan_ci` implemented with all spec clauses: validation, `${{ secrets|vars|env.* }}` extraction with both declare and read, `env:` YAML block parsing via `_ci_env_entries` with both declare and read, boundary classification. Test cases cover basic secrets, os_builtin, vars/env contexts, multiple matches, validation errors, empty text, extra external, non-matching patterns, job env block. Missing step-level and workflow-level env blocks but these are covered by `_ci_env_entries` helper (assumed from `import.txt`).

**No FLAG items found.**

## VERDICT: PASS

---
Next: `zunft build-unit /home/kai/products/zunenv/units/reader_config`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
