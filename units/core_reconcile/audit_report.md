[PASS] kp-audit core_reconcile (103.4s)

0. Spec Self-Contradictions & Precision Traps:
- `_case_both` logic: The design uses `all((r_defs, d_defs, r_defs.isdisjoint(d_defs)))` to check if both sets are non-empty and disjoint. In Python, `all()` on a tuple of sets evaluates the truthiness of the sets. An empty set is `False`. Therefore, if `r_defs` is empty, `all` is `False`. If `d_defs` is empty, `all` is `False`. If both are non-empty but not disjoint, `r_defs.isdisjoint(d_defs)` is `False`, so `all` is `False`. This correctly implements the requirement "If both `r_defs` and `d_defs` are non-empty and `r_defs.isdisjoint(d_defs)`".
- `_case_reads_only` logic: `req = True if True in reqs else (False if reqs == {False} else None)`. This correctly handles the three-state logic for `required` (True, False, or None/Mixed).

1. Field / Naming / Spec Drift:
- No drift detected. All inputs/outputs in `design.md` match `spec.md`.

2. Redundancy or Over-Engineering:
- None. The separation of validation helpers (`_validate_reconcile_lists`, `_validate_reconcile_opts`) is appropriate for a core engine.

3. Business Logic / Mutual-Exclusion Bugs:
- `_reconcile_one` logic: The order of checks is:
  1. `reads and decls` -> `_case_both`
  2. `reads` -> `_case_reads_only`
  3. `decls` -> `_case_decls_only`
  4. Else -> `undecided`
- This correctly handles the priority: if a variable has both a read and a declaration, it is reconciled as a potential conflict/alignment. If it only has a read, it's a missing declaration. If it only has a declaration, it's unused/shadowed. If it has neither, it's undecided.
- `_build_runtime_mismatches` uses a single loop with tuple equality `(b in b_set, r in decl_roles) == (True, True)` to avoid branching, which is a robust way to handle the logic.

4. Missing Critical Edge-Case Tests:
- `_case_both`: Missing a test case where `r_defs` is non-empty and `d_defs` is empty (should fall through to `len(d_defs) > 1` check, which is False, returning `aligned`).
- `_case_both`: Missing a test case where `r_defs` is empty and `d_defs` has 2+ items (should fall through to `len(d_defs) > 1` check, which is True, returning `default_conflict`).
- `_reconcile_one`: Missing a test case where `facts` contains a `write` role only (should fall through to the final `undecided` return).

5. Requirement-by-Requirement Audit:
REQ-1: PASS - `verdict_fingerprint` implemented with correct `ValueError` triggers and fingerprint logic.
REQ-2: PASS - `apply_decisions` and `_attach_decision` correctly handle fingerprint matching and state assignment.
REQ-3: PASS - `reconcile` correctly orchestrates cross-boundary checks, blind-spot degradation, and per-boundary logic.
REQ-4: PASS - `compute_exit_code` correctly implements the "proven clean" logic including `unreadable_count` and active decisions.
REQ-5: PASS - `diff_inventories` correctly handles set-based diffing and sorting.

VERDICT: PASS

---
Next: `zunft build-unit /home/kai/products/zunenv/units/core_reconcile`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
