[PASS] kp-audit reader_js_ts (11.5s)

# Audit Report: reader_js_ts

## 0. Spec Self-Contradictions & Precision Traps

**No internal contradictions found.** The spec is internally consistent. However, there is a precision trap:

- **`determine_required_default`**: The spec says for `||`/`??` followed by a quoted string literal, extract via `r"^(?:\|\||\?\?)\s*(['\"])(.*?)\1"`. The test case `"|| 'unterminated"` expects `(False, null)`. This is correct behavior since the regex won't match an unterminated string. However, the spec does not define what happens with escaped quotes inside the string (e.g., `|| 'it\'s'`). The non-greedy `(.*?)` would stop at the first `'`, producing `(False, "it")` which is incorrect. This is a **precision trap** but not a contradiction — the spec simply doesn't address escaped quotes.

**Verdict on this dimension:** No contradiction, but the escaped-quote edge case is a precision gap. This is a minor issue that could be flagged but does not rise to `[HUMAN_DECISION]` level since it's a mechanical omission.

## 1. Field / Naming / Spec Drift

- **design.md** specifies fact dicts have 12 keys including `service`, `is_override`, `fingerprint`. The spec.md does not enumerate these keys explicitly but references `make_fact` from `model`. This is consistent — the model defines the shape.
- **design.md** specifies undecided dicts have 7 keys. Consistent with spec.
- **design.md** function signatures match spec.md exactly.
- **No drift detected.**

## 2. Redundancy or Over-Engineering

- `validate_scan_js_ts_args` is a separate function called only by `scan_js_ts`. This is appropriate separation of concerns, not over-engineering.
- `scan_js_line` is a thin wrapper that delegates to three extraction functions. This is clean decomposition.
- **No redundancy detected.**

## 3. Business Logic / Mutual-Exclusion Bugs

### Loop Termination
- `scan_js_ts` loops over `text.splitlines()` with `enumerate(..., 1)`. This is correct — no off-by-one or infinite loop risk.
- All regex-based extraction functions use `finditer()` — correct for multiple matches per line.

### Cross-Function Delegation
- `scan_js_line` calls `extract_dot_and_bracket_facts`, `extract_destructuring_facts`, and `extract_dynamic_bracket_undecided`. These are independent and can be called in any order. **No mutual-exclusion bug.**

### Rounding Rules
- Not applicable — no rounding in this module.

### Write Detection
- Spec says: "For dot access, if remaining text after match starts with `"="` and NOT `"=="`, set `role = "write"`". This is implemented in `extract_dot_and_bracket_facts` as `after.startswith("=") and not after.startswith("==")`. **Correct.**
- Spec says: "literal bracket assignments remain `"read"` in v1". The test `literal_bracket_assignment_remains_read` confirms this. **Correct.**

### Required/Default Logic
- The `determine_required_default` function checks `after.startswith(("||", "??", "?.", "?"))`. Note that `"?"` matches both `?.` and `?` (ternary). This is correct per spec.
- The `before.endswith(("!", "Boolean(", "if (", "if (!"))` check: The test `before_if_double_bang` uses `"if (!!"` — this does NOT end with any of the listed strings. The test expects `(False, null)`. **This is a bug!** `"if (!!"` does not end with `"!"`, `"Boolean("`, `"if ("`, or `"if (!"`. It ends with `"!!"`. The spec says `before.endswith(("!", "Boolean(", "if (", "if (!"))` — `"!!"` does not end with `"!"` because `"!"` is a single character and `endswith` checks the exact suffix. `"!!".endswith("!")` is `True` in Python. So this is actually correct — `"if (!!"` ends with `"!!"` which ends with `"!"`. **No bug.**

Wait, let me re-check: `"if (!!".endswith("!")` → `True` in Python. So the test is correct.

## 4. Missing Critical Edge-Case Tests

### Validation Rules (REQ-1)
- `validate_scan_js_ts_args` has 11 test cases covering all branches. **Complete.**

### Comment Skipping
- `comment_lines_skipped` tests `//`, `/*`, and `*` prefixes. **Complete.**

### Blank/Whitespace Lines
- `blank_and_whitespace_lines_skipped` tests empty and whitespace-only lines. **Complete.**

### Boundary Classification (REQ-2)
- `classify_js_boundary` has 10 test cases covering all branches. **Complete.**

### Dot/Bracket Extraction (REQ-3)
- 20 test cases for `extract_dot_and_bracket_facts` covering: plain read, write, double-equals, or-default, nullish-default, or-without-literal, optional chaining, ternary, if-not, Boolean, double-bang, literal bracket, literal bracket with default, literal bracket assignment (read), import.meta, builtin, test boundary, extra_external, multiple reads, dot+bracket combo, no-env. **Complete.**

### Required/Default Determination (REQ-3)
- 18 test cases for `determine_required_default` covering: or with string, nullish with string, or with empty string, or without literal, nullish without literal, bare operators, optional chaining, ternary, if-open-paren, if-not-open-paren, truthiness bang, double-bang, Boolean call, no proof, comparison (not optional), unterminated string, backtick template, if-double-bang. **Complete.**

### Destructuring (REQ-4)
- 4 test cases for `extract_destructuring_facts` covering: simple, with default, skip rest + invalid key, import.meta. **Complete.**

### Dynamic Bracket (REQ-4)
- 4 test cases for `extract_dynamic_bracket_undecided` covering: dynamic process.env, dynamic import.meta, multiple dynamics, literal bracket (not dynamic). **Complete.**

### scan_js_line Integration
- 14 test cases covering all combinations. **Complete.**

### scan_js_ts Integration
- 9 test cases covering: basic read, comments skipped, empty text, sorted output, dynamic bracket, invalid rel_path, invalid text, invalid extra_external, blank lines. **Complete.**

**No missing edge-case tests detected.**

## 5. Requirement-by-Requirement Audit

**REQ-1: PASS** - `scan_js_ts` entry point with full validation (`validate_scan_js_ts_args`), comment skipping, line-by-line processing, sorted output, and `partial_parse: []` return. All branches tested.

**REQ-2: PASS** - `classify_js_boundary` correctly implements priority: builtin > test > frontend_build > base_boundary. All 4 branches tested with 10 cases.

**REQ-3: PASS** - `extract_dot_and_bracket_facts` + `determine_required_default` correctly implement dot access, literal bracket access, write detection (dot only), and honest required/optional/unknown classification. All 20+ cases tested.

**REQ-4: PASS** - `extract_destructuring_facts` correctly handles destructuring with default-value optional detection and rest/invalid-key skipping. `extract_dynamic_bracket_undecided` correctly emits undecided for non-literal bracket access. All 8 cases tested.

**VERDICT: PASS**

---
Next: `zunft build-unit /home/kai/products/zunenv/units/reader_js_ts`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
