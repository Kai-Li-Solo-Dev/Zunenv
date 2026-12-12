[PASS] kp-audit cli (98.1s)

0. Spec Self-Contradictions & Precision Traps:
- No internal contradictions found. The distinction between `_parse_simple` (1 positional), `_parse_decide` (2 positionals), and `_parse_clear` (2 positionals) is consistently enforced in `design.md`.
- The `_parse_flags` logic correctly handles `--json` as a special case to avoid it being treated as a value-flag, which aligns with the `spec.md` requirement for a boolean flag.
- Boundary rule for `repo_name` (fallback to `"repo"`) is consistently applied in `analyze_repo`.

1. Field / Naming / Spec Drift:
- `spec.md` REQ-1 defines `target_boundary` as a return key for `parse_argv`. `design.md` `_make_result` includes this key, and `_parse_decide` populates it. `_parse_clear` and `_parse_simple` do not populate it, leaving it `None`, which is consistent with the `str | None` type.

2. Redundancy or Over-Engineering:
- The separation of `_scan_code_file` and `_scan_config_file` is appropriate given the different logic required for AST-based readers vs. config-based readers (e.g., `compose` requiring `service_owners`).

3. Business Logic / Mutual-Exclusion Bugs:
- `_parse_flags` correctly handles the `i + 1 >= len(args)` check to prevent index out of bounds when a value-flag is provided at the end of the string.
- `_run_decide` correctly implements the "replace existing" logic by filtering out the old `finding_id` before appending the new decision.
- `_summarize` correctly distinguishes between `decided` (any decision) and `stale_decisions` (specifically those with `state: stale`).

4. Missing Critical Edge-Case Tests:
- `_parse_simple`: No test case for `check --json` (where `--json` is the only flag). `_parse_flags` handles this, but `_parse_simple`'s `len(pos) != 1` check is the primary gate.
- `_run_decide`: No test case for a `finding_id` that exists but has no `evidence` list (could cause `verdict_fingerprint` to fail if not handled by the core).
- `analyze_repo`: No test case for a directory that exists but is inaccessible (permission denied) during `walk_repo`.

5. Requirement-by-Requirement Audit:
REQ-1: PASS - `parse_argv` is fully decomposed into `_validate_argv`, `_parse_flags`, `_parse_simple`, `_parse_decide`, and `_parse_clear` with correct positional/flag counts.
REQ-2: PASS - `analyze_repo` implements the full pipeline including `walk_repo`, `_scan_file` dispatching, `make_coverage`, `reconcile`, and `diff_inventories`.
REQ-3: PASS - `format_report` correctly branches between `_format_json` and `_format_text`.
REQ-4: PASS - `run_cli` and `main` correctly handle the subcommand dispatching and exit code mapping (0 for success, 2 for errors).

VERDICT: PASS

---
Next: `zunft build-unit /home/kai/products/zunenv/units/cli`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
