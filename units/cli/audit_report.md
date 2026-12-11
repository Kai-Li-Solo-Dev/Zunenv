[PASS] kp-audit cli (5.9s)

# Audit Report for `cli` Unit

## 0. Spec Self-Contradictions & Precision Traps

**No internal contradictions found.** The spec is consistent and well-defined. No float-precision traps or undefined tie-breaking rules.

---

## 1. Field / Naming / Spec Drift

**No drift detected.** The design.md and test cases align with spec.md requirements.

---

## 2. Redundancy or Over-Engineering

**No significant redundancy.** The function decomposition is appropriate for the complexity.

---

## 3. Business Logic / Mutual-Exclusion Bugs

**Potential issue:** In `_run_decide`, the spec says "finds verdict matching `finding_id` (if not found, returns `exit_code = 2`)". The design implements this correctly. However, the `_run_decide` function calls `analyze_repo` which may raise `ValueError` for invalid repo paths, but the error handling is in `run_cli` which catches `ValueError` and returns exit code 2. This is consistent.

**No loop termination or cross-function reuse bugs detected.**

---

## 4. Missing Critical Edge-Case Tests

| Edge Case | Tested? | Notes |
|---|---|---|
| Empty argv | ✅ | `cases_run_cli.json`, `cases_parse_argv.json` |
| Non-list argv | ✅ | `cases_validate_argv.json` |
| Non-string elements | ✅ | `cases_validate_argv.json` |
| Unknown subcommand | ✅ | `cases_validate_argv.json` |
| Missing required flags | ✅ | `cases_parse_decide.json` |
| Invalid status values | ✅ | `cases_parse_decide.json` |
| Unknown flags | ✅ | `cases_parse_flags.json` |
| Missing flag values | ✅ | `cases_parse_flags.json` |
| Too many positionals | ✅ | `cases_parse_simple.json`, `cases_parse_decide.json`, `cases_parse_clear.json` |
| Finding not found in decide | ✅ | `cases_run_decide.json` |
| Invalid repo path | ✅ | `cases_run_check.json`, `cases_run_inventory.json`, `cases_run_scan.json` |
| Empty facts list | ✅ | `cases__current_vars.json` |
| Empty verdicts | ✅ | `cases__summarize.json` |
| All verdict types | ✅ | `cases__summarize.json` |
| Stale decisions | ✅ | `cases__summarize.json` |
| Blind spots in text output | ✅ | `cases__format_text.json` |
| Missing verdict fields | ✅ | `cases__format_text.json` |
| JSON output format | ✅ | `cases__format_json.json` |
| All subcommand dispatch | ✅ | `cases__dispatch.json` |
| Code file dispatch | ✅ | `cases__scan_code_file.json` |
| Config file dispatch | ✅ | `cases__scan_config_file.json` |
| Unknown file kind | ✅ | `cases__scan_file.json` |
| Empty repo analysis | ✅ | `cases_analyze_repo.json` |
| Nested path basename | ✅ | `cases_analyze_repo.json` |
| Trailing slash basename | ✅ | `cases_analyze_repo.json` |

**All critical edge cases appear to be covered.**

---

## 5. Requirement-by-Requirement Audit

**REQ-1: PASS** - `parse_argv` is fully implemented with `_validate_argv`, `_parse_flags`, `_make_result`, `_parse_simple`, `_parse_decide`, `_parse_clear`. All validation rules (non-list, empty, non-string elements, unknown subcommand, missing args, unknown flags, missing flag values, invalid status) are tested.

**REQ-2: PASS** - `analyze_repo` is fully implemented with `_scan_code_file`, `_scan_config_file`, `_scan_file`, `_current_vars`, `_summarize`. All file kind dispatch, boundary assignment, coverage building, reconciliation, and baseline diff logic are present and tested.

**REQ-3: PASS** - `format_report` is fully implemented with `_format_json` and `_format_text`. Both JSON and text formatting are tested with various report structures including non-aligned verdicts and blind spots.

**REQ-4: PASS** - `run_cli` and `main` are fully implemented with `_dispatch`, `_run_check`, `_run_inventory`, `_run_scan`, `_run_decide`, `_run_clear`. All subcommands, error handling (ValueError → exit code 2), and I/O writing are present and tested.

---

**VERDICT: PASS**

---
Next: `zunft build-unit /home/kai/products/zunenv/units/cli`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
