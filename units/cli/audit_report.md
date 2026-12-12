[PASS] kp-audit cli (9.6s)

# Audit Report for `cli` Unit

## 0. Spec Self-Contradictions & Precision Traps

**No internal contradictions found.** The spec is self-consistent. No float-precision traps exist. Boundary rules are clearly defined. The `## 0. Usage` section in structure_map.md is informational and does not contradict spec.md.

**Verdict: PASS** on this dimension.

---

## 1. Field / Naming / Spec Drift

- **`parse_argv` return shape**: spec.md says `dict` with keys `command`, `repo`, `json`, `finding_id`, `status`, `reason`, `target_boundary`. design.md `_make_result` produces exactly these 7 keys. ✅
- **`analyze_repo` return shape**: spec.md says 9 keys: `repo`, `verdicts`, `coverage`, `summary`, `exit_code`, `stale_decisions`, `third_party_consumed`, `baseline_diff`, `vars`. design.md `analyze_repo` produces exactly these 9 keys. ✅
- **`_run_scan` output**: spec.md says "saves `{"vars": report["vars"]}` via `save_baseline`". design.md `_run_scan` does exactly that. ✅
- **`_run_decide`**: spec.md says "finds verdict matching `finding_id`". design.md uses `{v.get("finding_id"): v for v in report["verdicts"]}.get(fid)`. ✅

**No drift found.**

---

## 2. Redundancy or Over-Engineering

- `_validate_argv` checks `argv[0] not in SUBCOMMANDS`, then `parse_argv` also checks `cmd in ("check", "inventory", "scan")` etc. This is **not redundant** — `_validate_argv` validates the full list structure, `parse_argv` dispatches by command. ✅
- `_scan_code_file` and `_scan_config_file` are clean separations. ✅
- All helper functions are compact and single-purpose. ✅

**No over-engineering detected.**

---

## 3. Business Logic / Mutual-Exclusion Bugs

- **`_run_decide` fingerprint computation**: design.md calls `verdict_fingerprint(fid, match.get("evidence", []))`. The spec.md says `verdict_fingerprint(finding_id, verdict.get("evidence", []))`. These are consistent. ✅
- **`_run_decide` decision replacement**: design.md filters out existing decision with same `finding_id`, then appends new one. This correctly implements "replacing any existing item with the same `finding_id`" from spec.md. ✅
- **`_run_clear`**: design.md filters out decision with matching `finding_id`. Spec.md says "removes any decision with matching `finding_id`". ✅
- **`_dispatch`**: maps all 5 commands correctly. ✅
- **`run_cli` error handling**: catches `ValueError` from `parse_argv` and returns exit code 2. Spec.md also says "Any `ValueError` from I/O or config returns exit code 2". ✅

**No bugs found.**

---

## 4. Missing Critical Edge-Case Tests

Checking each validation rule and boundary:

| Rule/Boundary | Test Coverage |
|---|---|
| `_validate_argv`: not a list | ✅ `cases__validate_argv.json` |
| `_validate_argv`: empty list | ✅ |
| `_validate_argv`: non-string element | ✅ (string and bool) |
| `_validate_argv`: unknown subcommand | ✅ |
| `_parse_flags`: `--json` flag | ✅ |
| `_parse_flags`: value flags | ✅ |
| `_parse_flags`: missing flag value | ✅ |
| `_parse_flags`: unknown flag | ✅ |
| `_parse_simple`: missing repo | ✅ |
| `_parse_simple`: too many positionals | ✅ |
| `_parse_simple`: unknown flag | ✅ |
| `_parse_decide`: missing `--status` | ✅ |
| `_parse_decide`: missing `--reason` | ✅ |
| `_parse_decide`: invalid status | ✅ |
| `_parse_decide`: missing positional | ✅ |
| `_parse_decide`: too many positionals | ✅ |
| `_parse_decide`: flag without value | ✅ |
| `_parse_decide`: unknown flag | ✅ |
| `_parse_clear`: missing finding_id | ✅ |
| `_parse_clear`: too many positionals | ✅ |
| `_parse_clear`: unknown flag | ✅ |
| `_scan_code_file`: all 3 code kinds | ✅ |
| `_scan_code_file`: non-code kinds return None | ✅ |
| `_scan_config_file`: all 4 config kinds | ✅ |
| `_scan_config_file`: non-config kinds return None | ✅ |
| `_scan_file`: unknown kind | ✅ |
| `_scan_file`: python kind | ✅ |
| `_scan_file`: env_file kind | ✅ |
| `_current_vars`: empty | ✅ |
| `_current_vars`: multiple boundaries | ✅ |
| `_current_vars`: duplicates | ✅ |
| `_summarize`: empty | ✅ |
| `_summarize`: aligned only | ✅ |
| `_summarize`: drift only | ✅ |
| `_summarize`: undecided only | ✅ |
| `_summarize`: with decisions (active/stale) | ✅ |
| `_summarize`: mixed | ✅ |
| `_summarize`: aligned with stale decision | ✅ |
| `analyze_repo`: empty repo | ✅ |
| `analyze_repo`: nested path | ✅ |
| `analyze_repo`: trailing slash | ✅ |
| `format_report`: JSON mode | ✅ |
| `format_report`: text mode | ✅ |
| `format_report`: default (text) | ✅ |
| `_format_json`: simple dict | ✅ |
| `_format_json`: nested with bool/null | ✅ |
| `_format_json`: empty dict | ✅ |
| `_format_text`: aligned only | ✅ |
| `_format_text`: non-aligned + blind spots | ✅ |
| `_format_text`: missing fields | ✅ |
| `_run_check`: invalid repo | ✅ |
| `_run_inventory`: invalid repo | ✅ |
| `_run_inventory`: empty repo text | ✅ |
| `_run_scan`: invalid repo | ✅ |
| `_run_scan`: empty repo text | ✅ |
| `_run_decide`: finding found | ✅ |
| `_run_decide`: finding not found | ✅ |
| `_run_decide`: JSON output | ✅ |
| `_run_clear`: text output | ✅ |
| `_run_clear`: JSON output | ✅ |
| `_run_clear`: missing finding | ✅ |
| `_dispatch`: all 5 commands | ✅ |
| `run_cli`: empty argv | ✅ |
| `run_cli`: unknown subcommand | ✅ |
| `run_cli`: missing repo | ✅ |
| `run_cli`: missing --status | ✅ |
| `run_cli`: missing finding_id | ✅ |
| `run_cli`: unknown flag | ✅ |
| `run_cli`: invalid status | ✅ |
| `run_cli`: finding not found | ✅ |
| `run_cli`: clear success | ✅ |
| `main`: empty argv | ✅ |
| `main`: unknown subcommand | ✅ |
| `main`: missing repo | ✅ |
| `main`: missing status | ✅ |
| `main`: clear success | ✅ |
| `parse_argv`: all 5 commands | ✅ |
| `parse_argv`: all error cases | ✅ |

**All critical edge cases are covered.** ✅

---

## 5. Requirement-by-Requirement Audit

**REQ-1: PASS** - `parse_argv` is fully implemented with `_validate_argv`, `_parse_flags`, `_make_result`, `_parse_simple`, `_parse_decide`, `_parse_clear`. All validation rules from spec.md are present. Test cases cover all error branches.

**REQ-2: PASS** - `analyze_repo` is fully implemented with `_scan_code_file`, `_scan_config_file`, `_scan_file`, `_current_vars`, `_summarize`. All 9 return keys match spec.md. Delegation to readers is correct. Coverage, decisions, baseline, and reconciliation are all wired correctly.

**REQ-3: PASS** - `format_report` delegates to `_format_json` and `_format_text`. JSON output uses `json.dumps(indent=2, sort_keys=True)`. Text output shows header, summary, non-aligned verdicts, and blind spots. All match spec.md.

**REQ-4: PASS** - `run_cli` and `main` are fully implemented with `_dispatch`, `_run_check`, `_run_inventory`, `_run_scan`, `_run_decide`, `_run_clear`. Error handling catches `ValueError` and returns exit code 2. All 5 subcommands behave as specified. Test cases cover all success and error paths.

---

**VERDICT: PASS**

---
Next: `zunft build-unit /home/kai/products/zunenv/units/cli`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
