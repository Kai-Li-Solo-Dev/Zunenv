[PASS] kp-audit cli (5.9s)

# Audit Report for `cli` Unit

## 0. Spec Self-Contradictions & Precision Traps

**No internal contradictions found.** The spec is consistent with itself and with `structure_map.md` Section 0 Usage.

**Potential precision trap:** `analyze_repo` returns `"stale_decisions": summary["stale_decisions"]` as a separate top-level key, but `summary` already contains `stale_decisions`. This is redundant but not contradictory.

**No unratified boundary gaps** — all boundary conditions are explicitly defined in design.md and tested.

---

## 1. Field / Naming / Spec Drift

**No drift detected.** The design.md faithfully implements all spec requirements. Function signatures, return shapes, and delegation patterns match exactly.

---

## 2. Redundancy or Over-Engineering

**Minor redundancy:** `_summarize` computes `stale_decisions` count, then `analyze_repo` stores it both in `summary` and as a top-level `"stale_decisions"` key. This is acceptable for convenience.

**No over-engineering** — all helper functions are justified by the spec's requirements.

---

## 3. Business Logic / Mutual-Exclusion Bugs

**No bugs detected.** Key logic verified:
- `_parse_flags` correctly handles `--json` as boolean flag vs value flags
- `_scan_file` correctly falls through from code to config readers
- `_run_decide` correctly filters out existing decision before appending new one
- `_run_clear` correctly filters by `finding_id`
- `_summarize` correctly counts `aligned`, `drift`, `undecided`, `decided`, `stale_decisions`

---

## 4. Missing Critical Edge-Case Tests

**All critical edge cases are covered.** Verified against every validation rule and boundary:

| Edge Case | Test Present |
|---|---|
| Empty argv | ✅ `cases_validate_argv.json`, `cases_parse_argv.json`, `cases_run_cli.json` |
| Non-list argv | ✅ `cases_validate_argv.json` |
| Non-string elements | ✅ `cases_validate_argv.json` |
| Unknown subcommand | ✅ `cases_validate_argv.json`, `cases_parse_argv.json` |
| Missing repo | ✅ `cases_parse_simple.json`, `cases_parse_argv.json` |
| Missing finding_id | ✅ `cases_parse_decide.json`, `cases_parse_clear.json` |
| Missing --status | ✅ `cases_parse_decide.json` |
| Missing --reason | ✅ `cases_parse_decide.json` |
| Invalid --status value | ✅ `cases_parse_decide.json` |
| Unknown flags | ✅ `cases_parse_flags.json`, `cases_parse_simple.json` |
| Missing flag value | ✅ `cases_parse_flags.json` |
| Too many positionals | ✅ `cases_parse_simple.json`, `cases_parse_decide.json`, `cases_parse_clear.json` |
| Finding not found (decide) | ✅ `cases_run_decide.json`, `cases_run_cli.json` |
| Invalid repo path | ✅ `cases_run_check.json`, `cases_run_inventory.json`, `cases_run_scan.json` |
| Empty facts | ✅ `cases__current_vars.json` |
| Empty verdicts | ✅ `cases__summarize.json` |
| Unknown file kind | ✅ `cases__scan_file.json`, `cases__scan_code_file.json`, `cases__scan_config_file.json` |
| JSON output format | ✅ `cases__format_json.json`, `cases_format_report.json` |
| Text output with blind spots | ✅ `cases__format_text.json` |
| Stale decisions | ✅ `cases__summarize.json` |

---

## 5. Requirement-by-Requirement Audit

**REQ-1: PASS** — `parse_argv` fully implemented with `_validate_argv`, `_parse_flags`, `_make_result`, `_parse_simple`, `_parse_decide`, `_parse_clear`. All validation rules tested. Return dict has all 8 required keys.

**REQ-2: PASS** — `analyze_repo` fully implemented with `_scan_code_file`, `_scan_config_file`, `_scan_file`, `_current_vars`, `_summarize`. Correctly dispatches by file kind, builds coverage, loads decisions/baseline, reconciles, computes exit code and baseline diff. Returns all 11 required keys.

**REQ-3: PASS** — `format_report` delegates to `_format_json` (indented JSON with trailing newline) and `_format_text` (header, summary, non-aligned verdicts, blind spots). All formatting rules implemented.

**REQ-4: PASS** — `run_cli` catches `ValueError` from parsing and returns exit code 2. `main` writes stdout/stderr and returns exit code. All five subcommands (`_run_check`, `_run_inventory`, `_run_scan`, `_run_decide`, `_run_clear`) implemented with correct exit codes and output formats.

---

**VERDICT: PASS**

---
Next: `zunft build-unit /home/kai/products/zunenv/units/cli`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
