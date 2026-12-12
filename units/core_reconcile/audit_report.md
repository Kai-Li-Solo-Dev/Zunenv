[PASS] kp-audit core_reconcile (5.9s)

## Audit Report for `core_reconcile`

### 0. Spec Self-Contradictions & Precision Traps

**No internal contradictions found.** The spec is consistent across all requirements. No float-precision traps exist. Boundary rules are clearly defined. The `## 0. Usage` section in structure_map.md does not introduce conflicting requirements.

**No `[HUMAN_DECISION]` items needed.**

---

### 1. Field / Naming / Spec Drift

- **Consistent**: `verdict_fingerprint`, `apply_decisions`, `reconcile`, `compute_exit_code`, `diff_inventories` all match between spec.md and design.md.
- **Consistent**: All helper function names (`_attach_decision`, `_case_both`, `_case_reads_only`, etc.) are documented in design.md and referenced in test cases.
- **No drift detected.**

---

### 2. Redundancy or Over-Engineering

- **No redundancy.** Each function serves a distinct purpose in the reconciliation pipeline.
- The decomposition into small helper functions (`_validate_reconcile_lists`, `_validate_reconcile_opts`, `_validate_reconcile_inputs`) is appropriate for testability and clarity.

---

### 3. Business Logic / Mutual-Exclusion Bugs

- **Loop termination**: All loops are bounded by finite input lists. No infinite loop risk.
- **Cross-function reuse**: `_case_decls_only` correctly calls `make_verdict` once at the end. `_reconcile_one` correctly delegates to `_case_both`, `_case_reads_only`, or `_case_decls_only`.
- **Rounding rules**: No rounding involved.
- **No mutual-exclusion bugs detected.**

---

### 4. Missing Critical Edge-Case Tests

| Rule / Branch | Test Coverage | Status |
|---|---|---|
| `verdict_fingerprint` empty finding_id | `cases_verdict_fingerprint.json` covers empty, whitespace, non-list evidence, non-dict in list | ✅ |
| `apply_decisions` duplicate finding_id last wins | `cases_apply_decisions.json` covers this | ✅ |
| `_case_both` default conflict with override | `cases__case_both.json` covers override-only decls, non-override selection | ✅ |
| `_case_both` decl_vs_decl conflict | `cases__case_both.json` covers this | ✅ |
| `_case_reads_only` mode="cli" optional allowed | `cases__case_reads_only.json` covers this | ✅ |
| `_case_decls_only` shadowed takes precedence over blind spot | `cases__case_decls_only.json` covers this | ✅ |
| `_case_decls_only` os_builtin and third_party_service | `cases__case_decls_only.json` covers both | ✅ |
| `_build_runtime_mismatches` empty build_boundaries | `cases__build_runtime_mismatches.json` covers this | ✅ |
| `_public_secret_mismatches` duplicate facts same var/boundary | `cases__public_secret_mismatches.json` covers this | ✅ |
| `reconcile` only write fact produces empty list | `cases_reconcile.json` covers this | ✅ |
| `reconcile` reconcile_boundaries empty list | `cases_reconcile.json` covers this | ✅ |
| `compute_exit_code` decision is dict but state not active | `cases_compute_exit_code.json` covers "pending" state | ✅ |
| `compute_exit_code` decision is not dict (string) | `cases_compute_exit_code.json` covers this | ✅ |
| `diff_inventories` duplicate var in list | `cases_diff_inventories.json` covers this | ✅ |
| `diff_inventories` boundary empty list | `cases_diff_inventories.json` covers this | ✅ |

**No missing critical edge-case tests detected.**

---

### 5. Requirement-by-Requirement Audit

**REQ-1**: PASS - `verdict_fingerprint` is fully implemented in design.md with validation, evidence fingerprint collection, and fallback to `norm_fingerprint(finding_id.strip())`. Test cases cover empty/whitespace finding_id, non-list evidence, and non-dict in evidence list.

**REQ-2**: PASS - `apply_decisions` is fully implemented with `_attach_decision` helper. Indexing by `finding_id` with last-wins, fingerprint staleness check, and `"decision": None` for unmatched verdicts. Test cases cover no decisions, stale decision, invalid inputs, and duplicate finding_id.

**REQ-3**: PASS - `reconcile` is fully implemented with all sub-functions (`_validate_reconcile_inputs`, `_has_repo_blind_spot`, `_target_boundaries`, `_case_both`, `_case_reads_only`, `_case_decls_only`, `_reconcile_one`, `_build_runtime_mismatches`, `_public_secret_mismatches`, `_cross_boundary_mismatches`). All validation rules, boundary conditions, blind-spot degradation, and decision overlay are covered. Test cases cover all branches including edge cases (empty reconcile_boundaries, only write facts, mixed required values).

**REQ-4**: PASS - `compute_exit_code` is fully implemented with coverage checks (unreadable_count, undecided_count, unsupported_count, partial_parse_count) and verdict checks (aligned or active decision). Test cases cover all branches including non-dict decision, stale decision, and various coverage counts.

**REQ-5**: PASS - `diff_inventories` is fully implemented with validation of dict structure, conversion to (boundary, var) pairs, and sorted output. Test cases cover added, removed, unchanged, empty maps, duplicate vars, and boundary empty list.

---

**VERDICT: PASS**

---
Next: `zunft build-unit /home/kai/products/zunenv/units/core_reconcile`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
