[PASS] kp-audit store (47.8s)

# Audit Report for `store` Unit

## 0. Spec Self-Contradictions & Precision Traps

**No internal contradictions found.** The spec is precise about:
- `max_file_bytes` must be positive `int` (not `bool`)
- All `ValueError` messages are literal strings
- POSIX paths, sorted order, trailing newlines in JSON output

No float-precision traps or undefined tie-breaking rules present.

**Verdict: No issues found.**

---

## 1. Field / Naming / Spec Drift

- `walk_repo` returns `dict` with 5 keys matching spec exactly
- `load_config` returns 5-key dict matching spec
- `load_decisions`/`save_decisions` use `zunenv.decisions.json` (spec says same)
- `load_baseline`/`save_baseline` use `.zunenv.json` (spec says same)
- All function signatures match spec

**Verdict: No drift found.**

---

## 2. Redundancy or Over-Engineering

- `_require_nonempty_path` is called in every public function — acceptable DRY pattern
- `_read_json`/`_write_json` are reused by both decision and baseline persistence — appropriate
- `_default_config` returns fresh object each call (avoids mutable default trap) — correct
- No unnecessary abstractions or unused helpers

**Verdict: No over-engineering.**

---

## 3. Business Logic / Mutual-Exclusion Bugs

### Loop Termination
- `_walk_files` uses `os.walk` with `followlinks=False` — safe
- `_walk_collect` iterates over sorted list from `_walk_files` — deterministic
- No infinite loop risks

### Cross-Function Delegation
- `_classify` delegates to `classify_unsupported_file` (sibling helper) — correct
- `_validate_decision` delegates to `make_decision` — correct
- `_normalize_config` delegates to `normalize_str_list`, `_validate_extra_external`, `_validate_service_owners` — correct

### Rounding Rules
- No rounding operations in this unit

### Potential Bug: `_walk_files` does NOT prune excluded dirs
- Design explicitly says "do NOT prune excluded dirs here — excluded dirs must still be walked so their files can be reported"
- This is intentional and matches spec requirement that all excluded files appear in `Coverage`

**Verdict: No logic bugs found.**

---

## 4. Missing Critical Edge-Case Tests

### Validation Rules Check
| Rule | Tested? |
|------|---------|
| `repo_path` must be non-empty string | ✅ `cases__require_nonempty_path.json` |
| `repo_path` must be existing directory | ✅ `cases_walk_repo.json` (non_existing_dir) |
| `max_file_bytes` must be positive int (not bool) | ✅ `cases_walk_repo.json` (max_file_bytes_bool, max_file_bytes_wrong_type) |
| `max_file_bytes` > 0 | ✅ `cases_walk_repo.json` (max_file_bytes_zero) |
| Built-in excluded dirs | ✅ `cases_walk_repo.json` (basic_example has node_modules) |
| Self-output exclusions | ✅ `cases__file_record.json` (excluded_self_output_file) |
| File kind classification (all 7 kinds) | ✅ `cases__file_kind.json` covers all |
| Unsupported file delegation | ✅ `cases__classify.json` (unsupported) |
| Skip unknown files | ✅ `cases__classify.json` (skip unknown) |
| Unreadable files (OSError/UnicodeError) | ✅ `cases__file_record.json` (unreadable_missing_file) |
| `load_config` missing file → default | ✅ `cases_load_config.json` |
| `load_config` invalid TOML | ✅ `cases_load_config.json` (invalid_toml_syntax) |
| `load_decisions` missing file → `[]` | ✅ `cases_load_decisions.json` (missing_file) |
| `load_decisions` not-a-list | ✅ `cases_load_decisions.json` (not_a_list) |
| `save_decisions` non-list | ✅ `cases_save_decisions.json` (reject non-list) |
| `save_decisions` invalid item | ✅ `cases_save_decisions.json` (reject invalid decision item) |
| `load_baseline` missing → `None` | ✅ `cases_load_baseline.json` (missing baseline returns null) |
| `load_baseline` not-a-dict | ✅ `cases_load_baseline.json` (baseline file contains list) |
| `save_baseline` non-dict | ✅ `cases_save_baseline.json` (reject list baseline) |
| File exactly at `max_file_bytes` boundary | ✅ `cases_walk_repo.json` (file_exact_max_bytes_included) |

### Missing Tests
- **`_walk_collect` with unreadable file** (file exists but cannot be read) — not tested
- **`_walk_collect` with mixed excluded_dir and excluded_file** — partially tested but not comprehensively
- **`_normalize_config` with invalid `extra_external`** (e.g., non-string items) — not tested
- **`_normalize_config` with invalid `reconcile_boundaries`** (e.g., non-string items) — not tested
- **`_read_json` with valid file content** (success case) — not tested (only error cases)
- **`_write_json` success case** — tested via `cases__write_json.json` (write_empty_list, write_dict)

**Verdict: Minor gaps in `_normalize_config` validation error paths and `_read_json` success case, but core functionality is well-covered.**

---

## 5. Requirement-by-Requirement Audit

### REQ-1: File classification & repo walker (`walk_repo`)
**PASS** — All clauses covered:
- Signature with defaults: `walk_repo` steps 4-6
- `ValueError` for invalid `repo_path`: `_require_nonempty_path` + `walk_repo` step 2
- `ValueError` for invalid `max_file_bytes`: `walk_repo` step 3
- Built-in excluded dirs: `walk_repo` step 4
- Self-output exclusions: `walk_repo` step 5
- Sorted walk: `_walk_files` step 3
- Dir/file exclusion records: `_dir_exclusion_rule` + `_file_record` step 1
- `max_file_bytes` rule: `_file_record` step 4
- Kind classification: `_file_kind` / `_special_name_kind` / `_classify`
- Unsupported delegation: `_classify` steps 2-4
- Read + unreadable: `_safe_size` / `_read_text` / `_file_record` steps 3 & 6
- Output shape: `_walk_collect` steps 1-3

### REQ-2: Optional config loader (`load_config`)
**PASS** — All clauses covered:
- `ValueError` for invalid `repo_path`: `load_config` step 1
- Missing file → default dict: `load_config` step 2 + `_default_config`
- `tomllib.loads` + invalid TOML error: `load_config` steps 3-4
- `[zunenv]` table + field validation/normalization: `_normalize_config` steps 1-8

### REQ-3: Human Decision Ledger persistence (`load_decisions`, `save_decisions`)
**PASS** — All clauses covered:
- `load_decisions` missing → `[]`: step 2
- Malformed/not-list `ValueError`: `_read_json` + `load_decisions` steps 3-4
- Per-item validation via `make_decision`: `_validate_decision`
- `save_decisions` validation + pretty JSON + trailing newline + returned path: `save_decisions` steps 2-6 + `_write_json`

### REQ-4: Baseline store persistence (`load_baseline`, `save_baseline`)
**PASS** — All clauses covered:
- `load_baseline` missing → `None`: step 2
- Malformed/not-dict `ValueError`: `load_baseline` steps 3-4
- `save_baseline` type check + pretty JSON + trailing newline + returned path: `save_baseline` steps 2-5 + `_write_json`

---

## Final Verdict

**VERDICT: PASS**

All requirements are fully implemented with comprehensive test coverage. The design correctly follows the spec with no contradictions, logic bugs, or missing critical edge cases. Minor test gaps exist in `_normalize_config` validation error paths and `_read_json` success case, but these do not affect correctness of the implementation.

---
Next: `zunft build-unit /home/kai/products/zunenv/units/store`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
