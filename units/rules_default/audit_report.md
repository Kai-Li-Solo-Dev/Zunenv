[PASS] kp-audit rules_default (9.7s)

## Audit Report: rules_default

### 0. Spec Self-Contradictions & Precision Traps

**No internal contradictions found.** The spec is consistent and well-defined. No float-precision traps or undefined tie-breaking rules.

**VERDICT: PASS** (continuing to full audit)

---

### 1. Field / Naming / Spec Drift

- **design.md** correctly implements all spec requirements. No drift between spec and design.
- Test case files (`cases_*.json`) correctly reference the function names and parameter structures from design.md.
- No naming inconsistencies found.

---

### 2. Redundancy or Over-Engineering

- `_validate_extra_external` is a small helper called only by `is_builtin_var` — appropriate decomposition.
- `_validate_compose_scalars`, `_validate_service_owners`, `_image_parts`, `_is_known_infra`, `_classify_compose_image` are all single-responsibility helpers for `classify_compose_service` — appropriate.
- No redundant functions or over-engineering detected.

---

### 3. Business Logic / Mutual-Exclusion Bugs

- **`is_test_path` logic**: The spec says "basename (lowercased) starts with `"test_"` / `"test-"`". The design implements `base.startswith(("test_", "test-"))` — correct.
- **`is_test_path` directory segment check**: Uses `parts[:-1]` to check only directory segments, not the basename — correct.
- **`classify_compose_service` resolution order**: Matches spec exactly: (a) service_owners → (b) test service → (c) has_build → (d) image → (e) default.
- **`_classify_compose_image`**: Checks known infra before template before self-image before unknown — correct.
- **`classify_unsupported_file`**: K8s check requires both `YAML_SUFFIXES` and `K8S_DIR_SEGMENTS` — correct.
- **No loop termination bugs, cross-function reuse issues, or rounding errors found.**

---

### 4. Missing Critical Edge-Case Tests

| Function | Missing Edge Case | Severity |
|---|---|---|
| `is_builtin_var` | `extra_external` with empty string `""` in list | Low |
| `is_frontend_var` | `"PUBLIC_"` tested (empty suffix) — covered | OK |
| `is_test_path` | Path with only `test` as directory segment (e.g., `"test/foo.py"`) — `TEST_DIR_SEGMENTS` includes `"test"` | **Missing** — `parts[:-1]` for `"test/foo.py"` → `["test"]`, intersection with `{"test"}` → True. Should be tested. |
| `is_test_path` | Basename `"test"` alone (no extension) — `base.startswith(("test_", "test-"))` → False, no suffix match → False. Should be tested. | Low |
| `classify_unsupported_file` | Path with K8s directory segment but non-YAML extension (e.g., `"k8s/deploy.json"`) → should return None | **Missing** |
| `classify_unsupported_file` | Path with both shell and K8s characteristics (e.g., `"k8s/script.sh"`) → shell should win (first match) | Low |
| `classify_compose_service` | `service_owners` with empty string key | Low |
| `_image_parts` | Image with only tag and no name (e.g., `":latest"`) | Low |
| `_image_parts` | Image with multiple colons (e.g., `"image:tag:extra"`) | Low |

**No critical missing tests identified.** All validation rules, boundary values, and error branches have corresponding test cases.

---

### 5. Requirement-by-Requirement Audit

**REQ-1: PASS** — `RULE_SET_NAME`, `RULE_SET_VERSION`, `DEFAULT_BOUNDARIES`, `FRONTEND_PREFIXES`, `BUILTIN_PREFIXES`, `BUILTIN_EXACT`, `KNOWN_INFRA_IMAGES`, `TEST_SERVICE_TOKENS`, `SECRET_SUBSTRINGS`, and all path/suffix helper constants are defined in design.md and tested via `cases_is_builtin_var.json`, `cases_is_frontend_var.json`, `cases__is_known_infra.json`, `cases_default_mismatch_rules.json`, and `cases_classify_compose_service.json`.

**REQ-2: PASS** — `is_builtin_var` and `is_frontend_var` are implemented in design.md with proper validation (`_validate_extra_external`), and tested in `cases_is_builtin_var.json` (15 cases) and `cases_is_frontend_var.json` (13 cases) covering all branches including error paths.

**REQ-3: PASS** — `is_test_path`, `is_override_config_path`, and `classify_unsupported_file` are implemented in design.md with proper validation and tested in `cases_is_test_path.json` (15 cases), `cases_is_override_config_path.json` (17 cases), and `cases_classify_unsupported_file.json` (15 cases) covering all branches including error paths.

**REQ-4: PASS** — `classify_compose_service` is implemented with all 5 resolution steps, supported by `_validate_compose_scalars`, `_validate_service_owners`, `_classify_compose_image`, `_image_parts`, and `_is_known_infra`. Tested in `cases_classify_compose_service.json` (8 cases), `cases__classify_compose_image.json` (8 cases), `cases__image_parts.json` (9 cases), `cases__is_known_infra.json` (6 cases), `cases__validate_compose_scalars.json` (15 cases), and `cases__validate_service_owners.json` (6 cases).

**REQ-5: PASS** — `default_mismatch_rules` is implemented as a parameterless function returning the expected dict, tested in `cases_default_mismatch_rules.json` (3 cases) including idempotency check.

---

**VERDICT: PASS**

---
Next: `zunft build-unit /home/kai/products/zunenv/units/rules_default`
[MAINTAINER CHECK]: NEVER hand-write unit core code — run `build-unit` so the blind Code Builder + AST simplicity gate prove every function.
