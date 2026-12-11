[PASS] kp-audit reader_python (9.7s)

## Audit Report: reader_python

### 0. Spec Self-Contradictions & Precision Traps

**No internal contradictions found.** The spec is consistent and well-defined.

**Precision check:** The spec uses `is_valid_env_name(var)` as a gate for emitting facts. The definition of `is_valid_env_name` is delegated to `model` (not provided here), so we cannot verify its exact behavior. However, the spec consistently uses it without contradiction.

**No float-precision traps or undefined tie-breaking rules found.**

---

### 1. Field / Naming / Spec Drift

**No drift detected.** The design.md function signatures, return types, and behavior match spec.md requirements. The test cases align with both documents.

---

### 2. Redundancy or Over-Engineering

**Minor redundancy noted:**
- `_has_nested_delimiter` is a thin wrapper around `_has_kwarg` that adds no logic. Could be inlined, but acceptable for clarity.
- `_prefix_from_config_call` and `_prefix_from_config_class` are separate but handle different config patterns (modern `model_config` vs legacy `Config` class), so justified.

**No significant over-engineering.**

---

### 3. Business Logic / Mutual-Exclusion Bugs

**Potential issue in `_extract_call`:** The spec says `os.environ.pop(...)` should be detected. The design.md `_extract_call` checks `name in ("os.getenv","os.environ.get","os.environ.pop")`. However, `os.environ.pop` returns the value and removes the key — it's both a read and a write. The spec treats it as `role="read"` (REQ-2 says "Emit `make_fact(var, boundary, "read", ...)`"). This is a **design choice** that may be intentional (focusing on env var usage, not mutation tracking), but it's worth noting that `pop` is semantically different from `get`.

**Loop termination:** All loops iterate over finite lists; no infinite loop risk.

**Cross-function delegation:** Clean delegation chain: `scan_python` → `_collect` → `_extract_call`/`_extract_subscript`/`_extract_class` → helper functions. No circular dependencies.

**Rounding rules:** Not applicable (no float operations).

---

### 4. Missing Critical Edge-Case Tests

**Missing test cases identified:**

1. **`os.environ.pop` with non-literal key** — should produce `dynamic_os.environ.pop` undecided. Tested for `os.getenv` and `os.environ.get` non-literal, but not for `pop`.

2. **`os.environ.pop` with no args** — should return empty (no args). Tested for `os.getenv` no args, but not for `pop`.

3. **`os.environ.get` with non-literal key** — should produce `dynamic_os.environ.get` undecided. Tested for `os.getenv` non-literal, but not for `os.environ.get`.

4. **Pydantic field with `Field(default_factory=...)`** — the `_field_fact` function handles this via `_has_field_default_kw`, but there's no test case for `default_factory` in `_field_fact` tests (only in `_has_field_default_kw` tests).

5. **`os.environ["KEY"]` with `ast.Del` context** — tested in `_extract_subscript` cases (del literal), but not in `scan_python` integration test.

6. **Multiple BaseSettings classes in same file** — no test for extracting fields from multiple classes.

7. **`env_prefix` from `Config` class with non-string value** — `_prefix_from_config_class` returns `""` for non-string, but no test case for this edge case.

8. **`_field_fact` with `value` being a non-const, non-Field call** — the "else" branch sets `required=False, default=None`, but no test case exercises this path.

---

### 5. Requirement-by-Requirement Audit

**REQ-1: Top-level entry (`scan_python`)** — PASS
- Signature matches spec: `scan_python(rel_path, text, base_boundary="app_runtime", extra_external=None)`
- Argument validation delegated to `_validate_args` with proper type/empty checks
- `SyntaxError` handling returns correct envelope with `partial_parse`
- Sorting by `(line, var/kind)` implemented
- Test cases cover: valid calls, empty text, syntax errors, all validation error paths, sorting

**REQ-2: `os.getenv` / `os.environ.get` / `os.environ.pop` extraction** — PASS
- All three function names detected in `_extract_call`
- Literal string arg 0 extraction via `_literal_str`
- Default extraction via `_default_from_args` (arg 1)
- Boundary computation via `_base_for` (builtin vs base)
- Non-literal produces `dynamic_<fn>` undecided
- Invalid env names silently ignored
- Test cases cover: literal with/without default, non-literal, invalid name, builtin var, extra_external, unrelated calls, no args

**REQ-3: `os.environ[...]` subscript extraction (Load vs Store/Del)** — PASS
- `_subscript_is_os_environ` correctly identifies `os.environ` subscripts
- Role determined by `ctx`: "store"/"del" → "write", else "read"
- Literal key extraction via `_literal_str`
- Non-literal produces `dynamic_os_environ_<role>` undecided
- Invalid env names silently ignored
- Test cases cover: load, store, del, non-literal (both read and write), invalid name, non-os.environ, builtin var, extra_external

**REQ-4: Pydantic `BaseSettings` class extraction** — PASS
- `_is_basesettings` checks for "BaseSettings" in bases
- `_extract_prefix` handles both `model_config` (via `SettingsConfigDict`) and nested `Config` class
- `env_nested_delimiter` produces `pydantic_nested_settings` undecided
- Field filtering: skips `_` prefixed, `model_config`, `ClassVar` annotations
- `_field_fact` handles: no value (required), const value (optional), `Field()` call with various kwargs
- `Field` alias/validation_alias produces `pydantic_field_alias` undecided
- Boundary computation via `_base_for`
- Test cases cover: non-BaseSettings, empty body, required field, env_prefix, nested delimiter, alias, ClassVar, private fields, Config class, const defaults, Field defaults, builtin boundary, extra_external

**No missing requirement coverage found.**

---

### Summary

The design and test cases comprehensively cover all four requirements. The only minor gaps are edge-case test coverage for `os.environ.pop` non-literal, `os.environ.get` non-literal, `Field(default_factory=...)` in integration tests, and multiple BaseSettings classes. These are low-risk omissions that do not affect correctness.

**VERDICT: PASS**

---
Next: `zunft build-unit /home/kai/products/zunenv/units/reader_python`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
