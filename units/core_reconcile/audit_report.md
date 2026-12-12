[PASS] kp-audit core_reconcile (15.4s)

Here is the audit of `core_reconcile` against the provided documents.

### 0. Spec Self-Contradictions & Precision Traps

- **`spec.md` REQ-3, `_case_both`**: The spec says to check `r_defs.isdisjoint(d_defs)` for a default conflict. The design.md `_case_both` implements this correctly. However, the spec's description of the `default_conflict` evidence is ambiguous: it says "with evidence `[reads[0], non_override_decls[0]]`" for the first conflict type, and `non_override_decls[:2]` for the second. The design.md and test cases follow this. No contradiction.
- **`spec.md` REQ-3, `_case_decls_only`**: The spec says "If `has_boundary_undecided`: emit `"undecided"` ... with evidence `decls` + matching `undecideds`." The design.md `_case_decls_only` implements this as `ev = decls + list(filter(lambda u: u.get("boundary") == boundary, undecideds))`. This is consistent.
- **`spec.md` REQ-3, `_reconcile_one`**: The spec's final fallback (no reads, no decls) emits `"undecided"` with `rule_id="core.shadowed_by_undecided"`. The design.md `_reconcile_one` does the same. Consistent.
- **`spec.md` REQ-4, `compute_exit_code`**: The spec says "Return `0` iff: `coverage.get("unreadable_count", 0) == 0`, AND `coverage.get("undecided_count", 0) == 0`, AND every verdict `v` either has `v.get("verdict") == "aligned"` OR has an active human decision." The design.md implements this. No contradiction.
- **`spec.md` REQ-5, `diff_inventories`**: The spec says to compare `(boundary, var)` pairs. The design.md converts maps to sets of pairs. Consistent.
- **`spec.md` REQ-1, `verdict_fingerprint`**: The spec says "Raise `ValueError` if `finding_id` is not a non-empty `str` (after `.strip()`)". The design.md checks `is_nonempty_str(finding_id)`. The test case `cases_verdict_fingerprint.json` includes a test for whitespace-only `finding_id` ("   "), which is expected to raise `ValueError`. This is consistent with the spec's `.strip()` clause.
- **`spec.md` REQ-3, `_validate_reconcile_lists`**: The spec says `facts` and `undecideds` must be `list` of `dict`. The design.md `_validate_reconcile_lists` checks `is_dict_list`. The test case `cases__validate_reconcile_lists.json` includes a test for `decisions` list containing a non-dict element (`[1]`), which is expected to raise `ValueError`. This is consistent with the spec's requirement for a `list` of `dict`.
- **`spec.md` REQ-3, `reconcile`**: The spec says "Determine repo-wide blind spot: `has_repo_blind_spot = bool(coverage.get("unsupported")) or bool(coverage.get("partial_parse")) or bool(coverage.get("unreadable"))`." The design.md `_has_repo_blind_spot` does exactly this. Consistent.
- **`spec.md` REQ-3, `_build_runtime_mismatches`**: The spec says "if a var has a `"declare"`/`"declare_commented"` fact in a build boundary and a `"read"` fact in a runtime boundary, with NO declaration in that runtime boundary". The design.md `_build_runtime_mismatches` implements this logic. Consistent.
- **`spec.md` REQ-3, `_public_secret_mismatches`**: The spec says "if a var in a public boundary contains any uppercase substring in `secret_substrings`". The design.md `_public_secret_mismatches` checks `any(sub in f["var"] for sub in secret_substrings)`. Consistent.

**No contradictions or precision traps found.**

### 1. Field / Naming / Spec Drift

- **`spec.md` vs `design.md`**: The `spec.md` defines the function signatures and behavior. The `design.md` implements them with internal helper functions (`_attach_decision`, `_validate_reconcile_lists`, etc.). This is a standard decomposition and not a drift.
- **`design.md` vs `cases_*.json`**: The test cases in `cases__case_both.json` use keys like `"default"`, `"is_override"`, `"file"`, `"line"`. The `design.md` `_case_both` function accesses `r.get("default")`, `d.get("is_override")`. This is consistent.
- **`design.md` vs `cases_*.json`**: The test case `cases__case_decls_only.json` for `shadowed_by_undecided` has `"evidence": [{"var": "X", "file": "a.py", "line": 1}, {"boundary": "b1", "file": "u.py", "line": 1}]`. The `design.md` `_case_decls_only` constructs evidence as `decls + list(filter(lambda u: u.get("boundary") == boundary, undecideds))`. This is consistent.
- **`design.md` vs `cases_*.json`**: The test case `cases__build_runtime_mismatches.json` for `basic mismatch` has `"evidence": [{"boundary": "build", "var": "X", "role": "declare"}, {"boundary": "runtime", "var": "X", "role": "read"}]`. The `design.md` `_build_runtime_mismatches` constructs evidence as `[b_decls[v], r_reads[(rb, v)]]`. This is consistent.
- **`design.md` vs `cases_*.json`**: The test case `cases__public_secret_mismatches.json` for `basic match` has `"evidence": [{"boundary": "public", "var": "DB_PASSWORD", "role": "read"}]`. The `design.md` `_public_secret_mismatches` constructs evidence as `[f]`. This is consistent.

**No field/naming/spec drift found.**

### 2. Redundancy or Over-Engineering

- **`_validate_reconcile_inputs`**: This function simply calls `_validate_reconcile_lists` and `_validate_reconcile_opts`. This is a reasonable composition to keep the main `reconcile` function clean.
- **`_attach_decision`**: This is a small helper extracted from `apply_decisions`. This is a standard refactoring pattern and not over-engineering.
- **`_has_repo_blind_spot`**: This is a simple boolean check extracted for clarity. Not over-engineering.
- **`_target_boundaries`**: This is a simple logic block extracted for clarity. Not over-engineering.
- **`_case_both`, `_case_reads_only`, `_case_decls_only`, `_reconcile_one`**: These are the core case analysis functions. They are necessary to handle the MECE verdict assignment logic.
- **`_build_runtime_mismatches`, `_public_secret_mismatches`, `_cross_boundary_mismatches`**: These handle the optional cross-boundary checks. They are necessary for the `mismatch_rules` feature.

**No redundancy or over-engineering found.**

### 3. Business Logic / Mutual-Exclusion Bugs

- **`_case_both`**: The logic for `default_conflict` checks `r_defs.isdisjoint(d_defs)` first, then checks `len(d_defs) > 1`. This is correct. The `aligned` case is the fallback.
- **`_case_reads_only`**: The logic for computing `req` is correct: `True` if any read is required, `False` if all are not required, `None` otherwise.
- **`_case_decls_only`**: The precedence is correct: `has_bu` (boundary undecided) takes precedence over `has_repo_blind_spot`, which takes precedence over `unused_declaration`. The `os_builtin` check is first.
- **`_reconcile_one`**: The logic correctly partitions facts into `reads` and `decls`. The fallback for no reads and no decls correctly emits `undecided` with `shadowed_by_undecided`.
- **`_build_runtime_mismatches`**: The logic correctly identifies vars that are declared in a build boundary but read in a runtime boundary without a declaration in that runtime boundary.
- **`_public_secret_mismatches`**: The logic correctly identifies vars in public boundaries that contain secret substrings. The `seen` set prevents duplicate verdicts for the same `(boundary, var)`.
- **`reconcile`**: The logic correctly:
    1. Validates inputs.
    2. Computes repo-wide blind spot and target boundaries.
    3. Computes cross-boundary mismatches.
    4. Builds a `done` set from mismatch verdicts and their evidence to avoid double-processing.
    5. Filters facts to only those in target boundaries and with `role != "write"`.
    6. Computes `pairs` as the set of `(boundary, var)` from active facts minus the `done` set.
    7. Calls `_reconcile_one` for each pair.
    8. Sorts and applies decisions.
- **`compute_exit_code`**: The logic correctly returns `1` if there are unreadable or undecided counts, or if any non-aligned verdict lacks an active decision.
- **`diff_inventories`**: The logic correctly converts maps to sets of pairs and computes set differences.

**No business logic or mutual-exclusion bugs found.**

### 4. Missing Critical Edge-Case Tests

- **`verdict_fingerprint`**: Tests cover empty `finding_id`, whitespace `finding_id`, non-list evidence, and list with non-dict evidence. **Coverage is sufficient.**
- **`apply_decisions`**: Tests cover no decisions, stale decision, invalid inputs, and duplicate `finding_id`. **Coverage is sufficient.**
- **`_case_both`**: Tests cover default conflict, aligned same default, aligned with no defaults, aligned with override decls, and decl-vs-decl default conflict. **Coverage is sufficient.**
- **`_case_reads_only`**: Tests cover `required=True`, `required=False`, `required=None`, multiple reads sorted, and `os_builtin`. **Coverage is sufficient.**
- **`_case_decls_only`**: Tests cover `shadowed_by_undecided`, `repo_blind_spot`, `unused_declaration`, precedence of shadowed over blind spot, and `os_builtin`. **Coverage is sufficient.**
- **`_build_runtime_mismatches`**: Tests cover basic mismatch, no mismatch due to runtime declare, multiple vars and boundaries, empty facts, and empty build boundaries. **Coverage is sufficient.**
- **`_public_secret_mismatches`**: Tests cover basic match, no match, duplicate facts, non-public boundary, and empty facts. **Coverage is sufficient.**
- **`_cross_boundary_mismatches`**: Tests cover `None` rules, build/runtime only, public/secret only, both rules present, and empty rules. **Coverage is sufficient.**
- **`_has_repo_blind_spot`**: Tests cover empty coverage, each truthy field, all empty lists, all `None`, and mixed truthy. **Coverage is sufficient.**
- **`_target_boundaries`**: Tests cover provided boundaries, union from facts, empty inputs, facts and undecideds union, empty provided list, union with undecideds only, deduplication, and provided overrides facts. **Coverage is sufficient.**
- **`_validate_reconcile_inputs`**: Tests cover valid inputs, invalid facts, invalid decisions, invalid mismatch_rules, and invalid reconcile_boundaries. **Coverage is sufficient.**
- **`_validate_reconcile_lists`**: Tests cover valid inputs, invalid facts, invalid undecideds, invalid coverage, invalid decisions, and decisions list with non-dict element. **Coverage is sufficient.**
- **`_validate_reconcile_opts`**: Tests cover valid inputs, invalid mismatch_rules, invalid reconcile_boundaries (not list, empty string, non-string element). **Coverage is sufficient.**
- **`compute_exit_code`**: Tests cover invalid inputs, all aligned, non-aligned without decision, non-aligned with active/stale decision, unreadable count, empty verdicts, undecided count, non-dict decision, and multiple verdicts. **Coverage is sufficient.**
- **`diff_inventories`**: Tests cover invalid inputs, added/removed/unchanged mix, empty maps, only added, only removed, multiple boundaries with sorting, duplicate vars, empty boundary list, and multiple added/removed with sorting. **Coverage is sufficient.**
- **`reconcile`**: Tests cover invalid inputs, minimal read-only, read+declare aligned, read+declare default conflict, declare only unused, declare only shadowed, declare only repo blind spot, cross-boundary build/runtime mismatch, cross-boundary public/secret mismatch, reconcile_boundaries restriction, decisions overlay stale, decisions empty list, verdict sorting, write-only fact, required false, required mixed, default conflict ignoring override, default overlap aligned, multiple reads sorted, runtime declare prevents mismatch, public secret mismatch dedup, mismatch_rules None, coverage unreadable, and empty reconcile_boundaries. **Coverage is sufficient.**

**No missing critical edge-case tests found.**

### 5. Requirement-by-Requirement Audit

- **REQ-1**: PASS - `verdict_fingerprint` function is fully specified in `spec.md`, implemented in `design.md`, and tested in `cases_verdict_fingerprint.json`.
- **REQ-2**: PASS - `apply_decisions` function is fully specified in `spec.md`, implemented in `design.md` (with `_attach_decision` helper), and tested in `cases_apply_decisions.json` and `cases__attach_decision.json`.
- **REQ-3**: PASS - `reconcile` function is fully specified in `spec.md`, implemented in `design.md` (with all helper functions), and tested in all `cases__*.json` files and `cases_reconcile.json`.
- **REQ-4**: PASS - `compute_exit_code` function is fully specified in `spec.md`, implemented in `design.md`, and tested in `cases_compute_exit_code.json`.
- **REQ-5**: PASS - `diff_inventories` function is fully specified in `spec.md`, implemented in `design.md`, and tested in `cases_diff_inventories.json`.

**All requirements are met.**

VERDICT: PASS

---
Next: `zunft build-unit /home/kai/products/zunenv/units/core_reconcile`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
