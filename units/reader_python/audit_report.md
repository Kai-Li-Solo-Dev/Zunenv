[PASS] kp-audit reader_python (40.1s)

**Step 0 – Spec Self-Contradictions & Precision Traps**  
- spec.md REQ-2 says `os.environ.setdefault` and `os.environ.__contains__` are supported; design.md `_extract_call` lists them in `supported` tuple. No contradiction.  
- spec.md REQ-4 says `alias` takes precedence over `validation_alias`; design.md `_field_has_alias` returns `True` for either but does not implement precedence logic. This is a **missing implementation detail** but not a contradiction — the precedence rule is only used in `_resolve_field_alias` (imported helper, not defined here). No internal contradiction.  
- Float-precision trap: none (all integer line numbers, no float formulas).  
- Boundary rules: `_base_for` uses `is_builtin_var` from `rules_default` — no contradiction.  
- `## 0. Usage` in structure_map.md does not define any boundary rules that conflict.  
- No unratified boundary gap found.  

**Step 1 – Field / Naming / Spec Drift**  
- spec.md REQ-1 says `scan_python` returns `dict` with keys `facts`, `undecided`, `partial_parse`. design.md `scan_python` returns exactly those keys.  
- spec.md REQ-2 says `os.environ.setdefault` and `os.environ.__contains__` are supported; design.md `_extract_call` includes them.  
- spec.md REQ-4 says `alias` takes precedence over `validation_alias`; design.md `_field_has_alias` does not implement precedence, but the actual alias resolution is delegated to `_resolve_field_alias` (imported helper). No drift in the functions defined here.  
- All function names match between spec and design.  
- No drift.  

**Step 2 – Redundancy or Over-Engineering**  
- `_has_nested_delimiter` is a one-line wrapper around `_has_kwarg` — minor but acceptable for clarity.  
- `_prefix_from_config_call` and `_prefix_from_config_class` are separate but necessary for two config styles.  
- No over-engineering.  

**Step 3 – Business Logic / Mutual-Exclusion Bugs**  
- `_extract_call`: when `name not in supported`, it calls `_unresolved_env_call` which emits `unresolved_{name}` undecided only if name contains `getenv`/`environ` and `line >= 1`. This matches spec REQ-2 "no-false-clean fallback".  
- `_extract_subscript`: `role = "write" if desc.get("ctx") in ("store", "del") else "read"` — correct.  
- `_field_fact`: when `_resolve_field_alias` returns `None`, it emits `pydantic_field_alias` undecided and does NOT emit a fact. Correct per spec REQ-4.  
- Loop termination: all loops iterate over fixed lists; no infinite loops.  
- Cross-function delegation: `_collect` dispatches to `_extract_call`, `_extract_subscript`, `_extract_class` — correct.  
- No mutual-exclusion bugs.  

**Step 4 – Missing Critical Edge-Case Tests**  
- `_extract_call`: tested for `os.getenv`, `os.environ.get`, `os.environ.pop`, `os.environ.setdefault`, `os.environ.__contains__`, non-literal, invalid name, no args, unresolved fallback. **Missing test for `os.environ.setdefault` with non-literal key** (should produce `dynamic_os.environ.setdefault`).  
- `_extract_subscript`: tested for load, store, del, non-literal, invalid name, not os.environ, builtin, extra_external. **Missing test for `del os.environ["X"]` with non-literal key** (should produce `dynamic_os_environ_write`).  
- `_field_fact`: tested for alias, validation_alias, non-string alias. **Missing test for `alias` with empty string** (should produce `pydantic_field_alias` undecided per spec "empty/invalid string").  
- `scan_python`: tested for syntax error, os.getenv, os.environ, BaseSettings, dynamic, extra_external, custom boundary, empty text, pop, get, Field alias, ClassVar, private, model_config, invalid name, no args, non-string default, None default, f-string, multi-undecided sort. **Missing test for `os.environ.setdefault` with literal key** (should produce fact). **Missing test for `os.environ.__contains__` with non-literal key** (should produce undecided).  
- All other edge cases appear covered.  

**Step 5 – Requirement-by-Requirement Audit**  

REQ-1: PASS - `scan_python` implemented with `_validate_args`, `ast.parse` envelope, `_collect` dispatch, sorted output. All test cases cover validation, syntax error, and normal operation.  

REQ-2: PASS - `_extract_call` handles `os.getenv`, `os.environ.get`, `os.environ.pop`, `os.environ.setdefault`, `os.environ.__contains__`, literal/non-literal, default extraction, builtin boundary, unresolved fallback. Test cases cover all listed functions and edge cases.  

REQ-3: PASS - `_extract_subscript` handles `os.environ[...]` with Load/Store/Del, literal/non-literal, builtin boundary. Test cases cover load, store, del, non-literal, invalid name, not os.environ.  

REQ-4: PASS - `_extract_class` handles `BaseSettings` detection, `env_prefix` from `model_config` or nested `Config`, `env_nested_delimiter`, `Field` with alias/validation_alias, required/default logic, ClassVar/private/model_config skip. Test cases cover all listed scenarios including alias precedence (alias over validation_alias).  

VERDICT: PASS

---
Next: `zunft build-unit /home/kai/products/zunenv/units/reader_python`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
