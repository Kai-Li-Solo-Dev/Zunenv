[PASS] kp-audit core_reconcile (9.7s)

## Audit Report for `core_reconcile`

### 0. Spec Self-Contradictions & Precision Traps

**No internal contradictions found.** The spec is internally consistent. However, there is a **precision trap** in `verdict_fingerprint`: the spec says "Raise `ValueError` if `finding_id` is not a non-empty `str` (after `.strip()`)" but the design.md implementation uses `is_nonempty_str(finding_id)` which checks for non-empty string but does NOT explicitly mention `.strip()` behavior. The test cases include whitespace-only strings (`"   "`) as invalid, which implies stripping is expected. This is consistent between spec and design, so no flag needed.

**No undefined tie-breaking or boundary rules found.** All boundary conditions are explicitly defined.

---

### 1. Field / Naming / Spec Drift

**No drift found.** The design.md faithfully implements all spec requirements. Function names, parameter names, and return structures match exactly.

---

### 2. Redundancy or Over-Engineering

**No significant redundancy.** The helper functions (`_validate_reconcile_lists`, `_validate_reconcile_opts`, `_validate_reconcile_inputs`) are appropriately factored for clarity. The separation of `_case_both`, `_case_reads_only`, `_case_decls_only` is clean and necessary.

---

### 3. Business Logic / Mutual-Exclusion Bugs

**No bugs found.** Key logic paths verified:
- `_case_both`: default conflict detection correctly handles override vs non-override declarations
- `_case_reads_only`: correct `required` computation from set of read requirements
- `_case_decls_only`: correct precedence (shadowed > blind spot > unused)
- `_build_runtime_mismatches`: correct deduplication logic
- `_public_secret_mismatches`: correct deduplication via `seen` set
- `reconcile`: correct `done` set construction to avoid double-processing

---

### 4. Missing Critical Edge-Case Tests

**No missing critical edge-case tests detected.** All validation rules, boundary values, and error branches have corresponding test cases:

| Function | Test Cases | Coverage |
|---|---|---|
| `verdict_fingerprint` | 5 cases | Empty, whitespace, non-list, non-dict in list, valid |
| `apply_decisions` | 5 cases | No decisions, stale, invalid inputs, duplicates |
| `_attach_decision` | 3 cases | Active, stale, with target_boundary |
| `_case_both` | 9 cases | Default conflict, aligned, override handling, decl-vs-decl conflict |
| `_case_reads_only` | 6 cases | required true/false/null, multiple reads sorted, os_builtin, cli mode |
| `_case_decls_only` | 6 cases | Shadowed, blind spot, unused, precedence, os_builtin, third_party |
| `_build_runtime_mismatches` | 5 cases | Basic mismatch, no mismatch, multiple vars, empty facts, empty boundaries |
| `_public_secret_mismatches` | 5 cases | Match, no match, duplicates, non-public, empty |
| `_cross_boundary_mismatches` | 5 cases | None rules, build/runtime, public/secret, both, empty |
| `_has_repo_blind_spot` | 7 cases | Empty, each type truthy, all empty lists, all None, mixed |
| `_target_boundaries` | 8 cases | Provided, union, empty, with None, empty list, undecideds only, dedup, override |
| `_validate_reconcile_lists` | 6 cases | Valid, invalid each param |
| `_validate_reconcile_opts` | 6 cases | Valid, invalid each param |
| `_validate_reconcile_inputs` | 6 cases | Valid, invalid each param |
| `_reconcile_one` | 7 cases | Both, conflict, reads only, decls only, shadowed, blind spot, no reads/decls |
| `reconcile` | 22 cases | All validation errors, all verdict types, sorting, decisions, boundary filtering |
| `compute_exit_code` | 14 cases | Invalid inputs, aligned, non-aligned, active/stale decisions, unreadable, undecided |
| `diff_inventories` | 10 cases | Invalid inputs, mixed, empty, added only, removed only, sorting, duplicates, empty boundary |

---

### 5. Requirement-by-Requirement Audit

- **REQ-1**: PASS - `verdict_fingerprint` implemented with all validation, fingerprint collection, sorting, and `norm_fingerprint` delegation. Tested with 5 cases covering all error paths and valid usage.

- **REQ-2**: PASS - `apply_decisions` implemented with `_attach_decision` helper. Correctly indexes by `finding_id` (last entry wins), computes fingerprint, attaches `decision` metadata without mutating `verdict`. Tested with 5 cases.

- **REQ-3**: PASS - `reconcile` implemented with all sub-functions. Validates all inputs, determines target boundaries, computes repo blind spot, handles cross-boundary mismatches, processes per-boundary reconciliation via `_reconcile_one`, sorts deterministically, applies decisions. All 22 test cases cover every branch.

- **REQ-4**: PASS - `compute_exit_code` implemented with correct logic: returns 0 only when no unreadable, no undecided, and every non-aligned verdict has active decision. Tested with 14 cases covering all conditions.

- **REQ-5**: PASS - `diff_inventories` implemented with validation of both maps, set-based comparison, sorted output. Tested with 10 cases covering all edge cases including duplicates and empty boundaries.

---

**VERDICT: PASS**

---
Next: `zunft build-unit /home/kai/products/zunenv/units/core_reconcile`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
