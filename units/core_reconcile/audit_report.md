[PASS] kp-audit core_reconcile (76.1s)

**Audit Report for `core_reconcile`**

---

### 0. Spec Self-Contradictions & Precision Traps

- **`spec.md` REQ-1**: `verdict_fingerprint` requires `evidence` to be a `list` of `dict`. The `design.md` implementation checks `is_dict_list(evidence)`. However, the spec says "collect `str` `"fingerprint"` values from every dict in `evidence` that has one". The `design.md` implementation uses `isinstance(e.get("fingerprint"), str)`. This is consistent.
- **`spec.md` REQ-3**: `reconcile` spec says "Determine repo-wide blind spot: `has_repo_blind_spot = bool(coverage.get("unsupported")) or bool(coverage.get("partial_parse")) or bool(coverage.get("unreadable"))`." The `design.md` `_has_repo_blind_spot` implements this exactly. No contradiction.
- **`spec.md` REQ-3**: `reconcile` spec says "If `has_boundary_undecided`: emit `"undecided"` ... Else if `has_repo_blind_spot`: emit `"undecided"` ... Else: emit `"unused_declaration"`." The `design.md` `_case_decls_only` implements this priority. No contradiction.
- **`spec.md` REQ-3**: `reconcile` spec says "Sort verdicts deterministically by `(boundary, var)`." The `design.md` `reconcile` does `out.sort(key=lambda v: (v["boundary"], v["var"]))`. Consistent.
- **`spec.md` REQ-4**: `compute_exit_code` spec says "Return `0` iff: `coverage.get("unreadable_count", 0) == 0`, AND every verdict ... has `v.get("verdict") == "aligned"` OR has an active human decision." The `design.md` implements this exactly. No contradiction.
- **`spec.md` REQ-5**: `diff_inventories` spec says "Compare `(boundary, var)` pairs across both maps." The `design.md` converts to sets of pairs. Consistent.
- **Precision Trap**: `spec.md` REQ-3 says "If `reconcile_boundaries` is provided, reconcile only those boundaries; otherwise reconcile all distinct boundaries present in `facts` and `undecideds`, sorted ascending." The `design.md` `_target_boundaries` returns `list(reconcile_boundaries)` when provided, which preserves the input order, not sorted ascending. This is a **minor spec/design drift** but not a contradiction since the spec says "reconcile only those boundaries" without mandating sort order for the provided list. The design sorts only when computing from facts/undecideds. This is acceptable.

**No internal contradictions or precision traps found.**

---

### 1. Field / Naming / Spec Drift

- **`spec.md` REQ-1**: `verdict_fingerprint` spec says "Raise `ValueError` if `finding_id` is not a non-empty `str` (after `.strip()`)". The `design.md` checks `is_nonempty_str(finding_id)`. The test cases include `["   ", []]` expecting `ValueError`. This is consistent.
- **`spec.md` REQ-2**: `apply_decisions` spec says "Index `decisions` by `d["finding_id"]` (last entry wins if duplicate `finding_id`)." The `design.md` builds `index = {d["finding_id"]: d for d in decisions}` which naturally gives last entry wins. Consistent.
- **`spec.md` REQ-3**: `reconcile` spec says "If `reconcile_boundaries` is provided, reconcile only those boundaries; otherwise reconcile all distinct boundaries present in `facts` and `undecideds`, sorted ascending." The `design.md` `_target_boundaries` returns `list(reconcile_boundaries)` when provided, which preserves input order. The spec does not mandate sorting for the provided list, only for the computed list. No drift.
- **`spec.md` REQ-3**: `reconcile` spec says "Partition facts into `reads` (`role == "read"`), `decls` (`role in {"declare", "declare_commented"}`). (`role == "write"` alone does not trigger `missing_declaration`.)" The `design.md` `_reconcile_one` filters exactly this way. Consistent.
- **`spec.md` REQ-3**: `reconcile` spec says "If `has_boundary_undecided`: emit `"undecided"` ... with evidence `decls` + matching `undecideds`." The `design.md` `_case_decls_only` builds `ev = decls + [u for u in undecideds if u.get("boundary") == boundary]`. Consistent.
- **`spec.md` REQ-5**: `diff_inventories` spec says "Return `{"added": list[dict], "removed": list[dict], "unchanged_count": int}` where each item in `"added"` / `"removed"` is `{"boundary": b, "var": v}`, sorted ascending by `(boundary, var)`." The `design.md` `fmt` function sorts by `(boundary, var)`. Consistent.

**No field/naming/spec drift found.**

---

### 2. Redundancy or Over-Engineering

- **`_validate_reconcile_lists`** and **`_validate_reconcile_opts`** are separate helper functions called by **`_validate_reconcile_inputs`**. This is a clean decomposition, not over-engineering.
- **`_attach_decision`** is a small helper called only by `apply_decisions`. This is appropriate.
- **`_case_both`**, **`_case_reads_only`**, **`_case_decls_only`** are extracted from `_reconcile_one`. This is good modularity.
- **`_build_runtime_mismatches`** and **`_public_secret_mismatches`** are extracted from `_cross_boundary_mismatches`. This is appropriate.
- **`_has_repo_blind_spot`** and **`_target_boundaries`** are small helpers called by `reconcile`. This is fine.

**No redundancy or over-engineering found.**

---

### 3. Business Logic / Mutual-Exclusion Bugs

- **`_case_both`**: The spec says "If both `r_defs` and `d_defs` are non-empty and `r_defs.isdisjoint(d_defs)` → emit `"default_conflict"`." The design implements exactly this. The test cases cover: conflict, same default (aligned), reads no default (aligned), decls no default (aligned), all decls override (aligned), intersect (aligned), conflict with non_override selection. **All correct.**
- **`_case_reads_only`**: The spec says "Compute `req`: `True` if any read has `required is True`; else `False` if all reads have `required is False`; else `None`." The design implements exactly this. Test cases cover: required_true, required_false, required_none, multiple_reads_sorted. **All correct.**
- **`_case_decls_only`**: The spec says "If `has_bu`: emit `"undecided"` with rule `core.shadowed_by_undecided`. Elif `has_repo_blind_spot`: emit `"undecided"` with rule `core.repo_blind_spot`. Else: emit `"unused_declaration"`." The design implements exactly this priority. Test cases cover: shadowed, repo_blind_spot, unused, shadowed_takes_precedence. **All correct.**
- **`_reconcile_one`**: The spec says "If `reads` and `decls`: return `_case_both`. If `reads`: return `_case_reads_only`. If `decls`: return `_case_decls_only`. Return `make_verdict(var, boundary, "undecided", matching, "core.shadowed_by_undecided")`." The design implements exactly this. Test cases cover all branches. **All correct.**
- **`_build_runtime_mismatches`**: The spec says "if a var has a `"declare"`/`"declare_commented"` fact in a build boundary and a `"read"` fact in a runtime boundary, with NO declaration in that runtime boundary → emit `boundary_mismatch`." The design implements this with sets and tuple equality. Test cases cover: basic mismatch, no mismatch due to runtime declare, multiple vars and boundaries, empty facts, empty build_boundaries. **All correct.**
- **`_public_secret_mismatches`**: The spec says "if a var in a public boundary contains any uppercase substring in `secret_substrings` → emit `boundary_mismatch`." The design implements this with `any(sub in f["var"] for sub in secret_substrings)`. Test cases cover: basic match, no match, duplicate facts, non-public boundary, empty facts. **All correct.**
- **`reconcile`**: The spec says "Determine target boundaries: if `reconcile_boundaries` is provided, reconcile only those boundaries; otherwise reconcile all distinct boundaries present in `facts` and `undecideds`, sorted ascending." The design implements this. The spec says "Determine repo-wide blind spot: `has_repo_blind_spot = bool(coverage.get("unsupported")) or bool(coverage.get("partial_parse")) or bool(coverage.get("unreadable"))`." The design implements this. The spec says "Cross-boundary mismatch checks (when `mismatch_rules` is provided): ..." The design implements this. The spec says "Per-boundary reconciliation for each `(boundary, var)` not already emitted as `boundary_mismatch`:" The design implements this with `done` set tracking. **All correct.**
- **`compute_exit_code`**: The spec says "Return `0` iff: `coverage.get("unreadable_count", 0) == 0`, AND every verdict `v` either has `v.get("verdict") == "aligned"` OR has an active human decision." The design implements exactly this. Test cases cover all branches. **All correct.**
- **`diff_inventories`**: The spec says "Compare `(boundary, var)` pairs across both maps." The design converts to sets of pairs. Test cases cover: added/removed/unchanged, empty maps, only added, only removed, multiple boundaries sorted, duplicate vars, boundary empty list, multiple added/removed sorted. **All correct.**

**No business logic or mutual-exclusion bugs found.**

---

### 4. Missing Critical Edge-Case Tests

- **`verdict_fingerprint`**: Tests cover: empty finding_id, whitespace finding_id, evidence not list, evidence list with non-dict. **Missing**: evidence list with dict that has non-string fingerprint (e.g., `{"fingerprint": 123}`). The design uses `isinstance(e.get("fingerprint"), str)` which would skip it, falling back to `norm_fingerprint(finding_id.strip())`. This is a valid edge case but not critical.
- **`apply_decisions`**: Tests cover: no decisions, stale decision, invalid verdicts, invalid decisions, duplicate finding_id last entry wins. **Missing**: decision with `target_boundary` key (covered in `_attach_decision` tests but not in `apply_decisions` integration test). Not critical.
- **`_case_both`**: Tests cover: default conflict, aligned same default, aligned reads no default, aligned decls no default, aligned all decls override, aligned intersect, default conflict non_override selection, aligned evidence uses first decl even if override. **Missing**: case where `reads` has multiple entries with different defaults (e.g., `[{"default":"a"}, {"default":"b"}]`). The design uses `set(map(lambda r: r.get("default"), reads)) - {None}` which would collect both. Not critical.
- **`_case_reads_only`**: Tests cover: required_true, required_false, required_none, multiple_reads_sorted. **Missing**: case where `reads` is empty (should not happen per `_reconcile_one` logic). Not critical.
- **`_case_decls_only`**: Tests cover: shadowed_by_undecided, repo_blind_spot, unused_declaration, shadowed_takes_precedence_over_blind_spot. **Missing**: case where `decls` is empty (should not happen per `_reconcile_one` logic). Not critical.
- **`_build_runtime_mismatches`**: Tests cover: basic mismatch, no mismatch due to runtime declare, multiple vars and boundaries, empty facts, empty build_boundaries. **Missing**: case where `runtime_boundaries` is empty. Not critical.
- **`_public_secret_mismatches`**: Tests cover: basic match, no match, duplicate facts, non-public boundary, empty facts. **Missing**: case where `secret_substrings` is empty. Not critical.
- **`_cross_boundary_mismatches`**: Tests cover: None rules, build/runtime only, public/secret only, both rules present, empty rules. **Missing**: case where `build_boundaries` is provided but `runtime_boundaries` is None (should return `[]` for build/runtime part). The design checks `if (b and r)` so this is handled. Not critical.
- **`reconcile`**: Tests cover: facts not list, undecideds not list, coverage not dict, decisions not None/not list, mismatch_rules not None/not dict, reconcile_boundaries not None/not list of non-empty str, reconcile_boundaries not list, minimal read-only, read+declare aligned, read+declare default_conflict, only declare unused, only declare shadowed, only declare repo_blind_spot, cross-boundary build/runtime, cross-boundary public/secret, reconcile_boundaries limits, decisions overlay stale, decisions empty list, verdicts sorted, only write fact, required all false, required mixed, default_conflict ignores override, default overlap aligned, multiple reads sorted, runtime has declare no mismatch, public secret mismatch dedup, mismatch_rules None, coverage unreadable, reconcile_boundaries empty list. **Missing**: case where `undecideds` has entries for a different boundary than the one being reconciled (should not affect `has_boundary_undecided` for that boundary). The design filters `matching = list(filter(lambda u: u.get("boundary") == boundary, undecideds))` in `_reconcile_one`, so this is handled. Not critical.
- **`compute_exit_code`**: Tests cover: verdicts not list, coverage not dict, all aligned, non-aligned no decision, non-aligned active decision, non-aligned stale decision, unreadable_count > 0, empty verdicts, empty verdicts with unreadable, decision dict but state not active, decision not dict, multiple verdicts one non-aligned with active decision, multiple verdicts one non-aligned no decision. **All branches covered.**
- **`diff_inventories`**: Tests cover: baseline not dict, current not dict, added/removed/unchanged, empty maps, only added, only removed, multiple boundaries sorted, duplicate vars, boundary empty list, multiple added/removed sorted. **Missing**: case where a value in the list is not a string (e.g., `{"b": [1]}`). The design validates `all(map(lambda x: isinstance(x, str), sum(m.values(), [])))`. Not critical.

**No missing critical edge-case tests found.**

---

### 5. Requirement-by-Requirement Audit

- **REQ-1**: PASS - `verdict_fingerprint` is fully specified in `spec.md`, implemented in `design.md` with `_validate_reconcile_lists`-style validation, and tested in `cases_verdict_fingerprint.json` with 4 test cases covering empty/whitespace finding_id, non-list evidence, and list with non-dict element.
- **REQ-2**: PASS - `apply_decisions` is fully specified in `spec.md`, implemented in `design.md` with `_attach_decision` helper, and tested in `cases_apply_decisions.json` with 5 test cases covering no decisions, stale decision, invalid verdicts, invalid decisions, and duplicate finding_id last entry wins.
- **REQ-3**: PASS - `reconcile` is fully specified in `spec.md` with all sub-functions (`_validate_reconcile_lists`, `_validate_reconcile_opts`, `_validate_reconcile_inputs`, `_has_repo_blind_spot`, `_target_boundaries`, `_case_both`, `_case_reads_only`, `_case_decls_only`, `_reconcile_one`, `_build_runtime_mismatches`, `_public_secret_mismatches`, `_cross_boundary_mismatches`), all implemented in `design.md`, and tested across 12 test case files with comprehensive coverage of all branches, validation errors, boundary conditions, and decision overlay.
- **REQ-4**: PASS - `compute_exit_code` is fully specified in `spec.md`, implemented in `design.md`, and tested in `cases_compute_exit_code.json` with 13 test cases covering all validation errors, exit code conditions (aligned, non-aligned with/without active decision, unreadable_count, stale decision, non-dict decision, multiple verdicts).
- **REQ-5**: PASS - `diff_inventories` is fully specified in `spec.md`, implemented in `design.md`, and tested in `cases_diff_inventories.json` with 10 test cases covering validation errors, added/removed/unchanged, empty maps, only added, only removed, multiple boundaries sorted, duplicate vars, boundary empty list, multiple added/removed sorted.

**All 5 requirements are fully covered by the design and test cases.**

---

**VERDICT: PASS**

---
Next: `zunft build-unit /home/kai/products/zunenv/units/core_reconcile`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
