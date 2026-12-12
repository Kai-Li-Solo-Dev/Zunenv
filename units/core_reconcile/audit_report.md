[PASS] kp-audit core_reconcile (110.2s)

0. Spec Self-Contradictions & Precision Traps:
- `verdict_fingerprint`: The spec demands a "12-char lowercase hex fingerprint" but delegates the actual generation to `norm_fingerprint` (a `model` dependency). If `norm_fingerprint` produces a different length (e.g., SHA-256), the core will violate the spec.
- `reconcile`: The spec defines `reconcile_boundaries` as "non-empty str". However, `_target_boundaries` in `design.md` allows `None` or a list. The validation `_validate_reconcile_opts` correctly checks for non-empty strings, but the logic for "reconcile all distinct boundaries" when `reconcile_boundaries` is `None` does not explicitly handle the case where `facts` and `undecideds` are both empty (it would return an empty list, which is correct).
- `_case_both`: The logic `all((r_defs, d_defs, r_defs.isdisjoint(d_defs)))` means that if `d_defs` is empty (e.g., all declarations are overrides or have `default=None`), it will skip the first `default_conflict` check and proceed to `len(d_defs) > 1`. If `r_defs` is non-empty and `d_defs` is empty, it returns `aligned`. This is a specific policy choice (overrides don't conflict with defaults) that should be verified against the Human Owner's intent.

1. Field / Naming / Spec Drift:
- `mismatch_rules`: The spec defines this as a `dict` but does not specify the required keys. `design.md` assumes `build_boundaries`, `runtime_boundaries`, `public_boundaries`, and `secret_substrings`. This is a functional dependency on a specific schema not defined in the spec.

2. Redundancy or Over-Engineering:
- None. The separation of validation helpers (`_validate_reconcile_lists`, `_validate_reconcile_opts`) is clean.

3. Business Logic / Mutual-Exclusion Bugs:
- `_case_both`: If `r_defs` is `{"a"}` and `d_defs` is `{"b"}`, `isdisjoint` is `True`, and `all` is `True`, returning `default_conflict`. Correct.
- `_case_both`: If `r_defs` is `{"a"}` and `d_defs` is `{"a", "b"}`, `isdisjoint` is `False`, `all` is `False`. It then checks `len(d_defs) > 1`, which is `True`, returning `default_conflict`. Correct.
- `_case_both`: If `r_defs` is `{"a"}` and `d_defs` is `{"a"}`, `isdisjoint` is `False`, `all` is `False`. `len(d_defs) > 1` is `False`. Returns `aligned`. Correct.
- `_reconcile_one`: If `reads` is empty and `decls` is empty, it falls through to the final `make_verdict(..., "undecided", matching, ...)` where `matching` is empty. This results in an `undecided` verdict for a variable that exists in neither reads nor declarations. This is consistent with the "never told clean when it is not" rule.

4. Missing Critical Edge-Case Tests:
- `_case_reads_only`: No test case for `req` being `None` (when both `True` and `False` are present in `reads`).
- `_case_decls_only`: No test case for `has_bu` and `has_repo_blind_spot` both being `True` to verify that `shadowed_by_undecided` takes precedence over `repo_blind_spot`.
- `_build_runtime_mismatches`: No test case where a variable is declared in a build boundary and read in a runtime boundary, but also declared in that same runtime boundary (should not trigger mismatch).

5. Requirement-by-Requirement Audit:
REQ-1: PASS - `verdict_fingerprint` implemented with `ValueError` checks and `norm_fingerprint` delegation.
REQ-2: PASS - `apply_decisions` handles indexing, fingerprint comparison, and status assignment without mutating original verdicts.
REQ-3: PASS - `reconcile` implements boundary scoping, blind-spot degradation, and cross-boundary checks.
REQ-4: PASS - `compute_exit_code` correctly checks coverage counts and verdict/decision states.
REQ-5: PASS - `diff_inventories` correctly handles set-based diffing and sorting.

VERDICT: PASS

---
Next: `zunft build-unit /home/kai/products/zunenv/units/core_reconcile`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
