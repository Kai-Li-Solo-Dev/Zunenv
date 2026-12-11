# reader_rust Design

Pure-logic Rust source reader. Turns `.rs` text into `facts` / `undecided`
records (plus an always-empty `partial_parse`). No I/O, no LLM.

Regexes used (all via `re.search` on the stripped line):

- RUNTIME: `r'(?:std::env::|env::)(var|var_os)\(\s*"([^"]+)"\s*\)'`
- MACRO:   `r'(option_env|env)!\(\s*"([^"]+)"\s*\)'`
- DYNAMIC: `r'(?:std::env::|env::)(?:var|var_os)\(\s*([^"\)\s][^\)]*)\)'`

`make_fact` / `make_undecided` return dicts; the sections below name the
exact keys involved so the Code Builder does not have to guess. We sort on
`"line"` plus the appropriate secondary key.

---

### _validate_scan_rust_args
- 拿到：rel_path: str, text: str, base_boundary: str, extra_external: list[str] | None
- 交出：None（出錯丟 `ValueError`）
- 要做的事：
  - 若 `not (isinstance(rel_path, str) and rel_path.strip())`：`raise ValueError("rel_path must be a non-empty string")`。
  - 若 `not isinstance(text, str)`：`raise ValueError("text must be a str")`。
  - 若 `not (isinstance(base_boundary, str) and base_boundary.strip())`：`raise ValueError("base_boundary must be a non-empty string")`。
  - 呼叫 `_validate_extra_external(extra_external)`（由 `rules_default` 驗證 `None | list[str]`，不符時它自己丟 `ValueError`）。
  - `return None`。
- 例子：
  - `_validate_scan_rust_args("src/a.rs", "x", "app_runtime", None)` → `None`
  - `_validate_scan_rust_args("", "x", "app_runtime", None)` → `ValueError("rel_path must be a non-empty string")`
  - `_validate_scan_rust_args("a.rs", None, "app_runtime", None)` → `ValueError("text must be a str")`
  - `_validate_scan_rust_args("a.rs", "x", "   ", None)` → `ValueError("base_boundary must be a non-empty string")`
  - `_validate_scan_rust_args("a.rs", "x", "b", "not-a-list")` → `ValueError`（由 `_validate_extra_external` 丟出）

### _rust_runtime_fact
- 拿到：rel_path: str, line_no: int, stripped: str, base_boundary: str, extra_external: list[str] | None
- 交出：dict | None — 非 `None` 時回傳 `make_fact` 產生的 dict，包含 keys：`var`、`boundary`、`role`、`file`、`line`、`snippet`、`required`、`source_rule`（其中 `kind == "read"`、`file == rel_path`） (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - `m = re.search(r'(?:std::env::|env::)(var|var_os)\(\s*"([^"]+)"\s*\)', stripped)`。
  - 若 `m is None`：回傳 `None`。
  - `var = m.group(2)`；若 `not is_valid_env_name(var)`：回傳 `None`。
  - `boundary = "os_builtin" if is_builtin_var(var, extra_external) else base_boundary`。
  - `required = (".unwrap()" in stripped) or (".expect(" in stripped)`。
  - 回傳 `make_fact(var, boundary, "read", rel_path, line_no, stripped, required=required, source_rule="rust_env")`（結果 dict 含 keys `var`、`boundary`、`role`、`file`、`line`、`snippet`、`required`、`source_rule`）。
- 例子：
  - `_rust_runtime_fact("a.rs", 1, 'let p = std::env::var("MY_PORT").expect("port");', "app_runtime", None)` → `make_fact("MY_PORT", "app_runtime", "read", "a.rs", 1, <snippet>, required=True, source_rule="rust_env")`，其 dict keys 為 `{var, boundary, kind, file, line, snippet, required, source_rule}`，其中 `kind == "read"`、`file == "a.rs"`（`MY_PORT` 非 builtin）
  - `_rust_runtime_fact("a.rs", 2, 'let p = env::var("MY_PORT");', "app_runtime", None)` → `required=False`
  - `_rust_runtime_fact("a.rs", 3, 'let p = env::var("PATH").unwrap();', "app_runtime", None)` → 若 `PATH` 為 builtin，`boundary == "os_builtin"`（`kind` 仍為 `"read"`、`file` 仍為 `"a.rs"`）
  - `_rust_runtime_fact("a.rs", 4, 'let p = env::var(name);', "app_runtime", None)` → `None`
  - `_rust_runtime_fact("a.rs", 5, '// std::env::var("X")', "app_runtime", None)` → `None`（呼叫端已先排除註解，此處僅表達字面比對不含註解）

### _rust_macro_fact
- 拿到：rel_path: str, line_no: int, stripped: str, base_boundary: str, extra_external: list[str] | None
- 交出：dict | None — 非 `None` 時回傳 `make_fact` 產生的 dict，包含 keys：`var`、`boundary`、`role`、`file`、`line`、`snippet`、`required`、`source_rule`（其中 `kind == "read"`、`file == rel_path`） (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - `m = re.search(r'(option_env|env)!\(\s*"([^"]+)"\s*\)', stripped)`。
  - 若 `m is None`：回傳 `None`。
  - `macro = m.group(1)`；`var = m.group(2)`；若 `not is_valid_env_name(var)`：回傳 `None`。
  - 若 `is_builtin_var(var, extra_external)`：`boundary = "os_builtin"`；否則若 `macro == "option_env"`：`boundary = "container_build"`；否則：`boundary = base_boundary`。
  - `required = (macro == "env")`。
  - 回傳 `make_fact(var, boundary, "read", rel_path, line_no, stripped, required=required, source_rule=f"{macro}!")`（結果 dict 含 keys `var`、`boundary`、`role`、`file`、`line`、`snippet`、`required`、`source_rule`）。
- 例子：
  - `_rust_macro_fact("a.rs", 1, 'option_env!("MY_BUILD_ID")', "app_runtime", None)` → `make_fact("MY_BUILD_ID", "container_build", "read", "a.rs", 1, <snippet>, required=False, source_rule="option_env!")`，其 dict keys 為 `{var, boundary, kind, file, line, snippet, required, source_rule}`，其中 `kind == "read"`、`file == "a.rs"`
  - `_rust_macro_fact("a.rs", 2, 'env!("MY_NAME")', "app_runtime", None)` → `boundary="app_runtime"`（若非 builtin）、`required=True`、`source_rule="env!"`（`kind` 仍為 `"read"`、`file` 仍為 `"a.rs"`）
  - `_rust_macro_fact("a.rs", 3, 'option_env!("PATH")', "app_runtime", None)` → 若 `PATH` 為 builtin，`boundary=="os_builtin"`
  - `_rust_macro_fact("a.rs", 4, 'let p = env::var("X").unwrap();', "app_runtime", None)` → `None`（無 `!`）

### _rust_dynamic_undecided
- 拿到：rel_path: str, line_no: int, stripped: str, base_boundary: str
- 交出：dict | None — 非 `None` 時回傳 `make_undecided` 產生的 dict，包含 keys：`kind`、`boundary`、`file`、`line`、`snippet`、`reason`（其中 `kind == "dynamic_rust_env"`、`file == rel_path`） (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - `m = re.search(r'(?:std::env::|env::)(?:var|var_os)\(\s*([^"\)\s][^\)]*)\)', stripped)`。
  - 若 `m is None`：回傳 `None`。
  - 回傳 `make_undecided("dynamic_rust_env", base_boundary, rel_path, line_no, stripped, reason="non-literal env var name")`（結果 dict 含 keys `kind`、`boundary`、`file`、`line`、`snippet`、`reason`）。
- 例子：
  - `_rust_dynamic_undecided("a.rs", 1, 'let v = env::var(name).unwrap();', "app_runtime")` → `make_undecided("dynamic_rust_env", "app_runtime", "a.rs", 1, <snippet>, reason="non-literal env var name")`，其 dict keys 為 `{kind, boundary, file, line, snippet, reason}`，其中 `kind == "dynamic_rust_env"`、`file == "a.rs"`
  - `_rust_dynamic_undecided("a.rs", 2, 'std::env::var_os(&k)?', "app_runtime")` → 同上 kind/boundary
  - `_rust_dynamic_undecided("a.rs", 3, 'let p = env::var("MY_PORT").unwrap();', "app_runtime")` → `None`（首字 `"` 不符合）
  - `_rust_dynamic_undecided("a.rs", 4, 'env!(\"X\")', "app_runtime")` → `None`

---

### _scan_rust_line
- 拿到：rel_path: str, line_no: int, raw: str, base_boundary: str, extra_external: list[str] | None
- 交出：list — `(facts_on_this_line, undecided_on_this_line)` (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - `stripped = raw.strip()`。
  - 若 `not stripped` 或 `stripped.startswith("//")`：回傳 `[[], []]`。
  - `fact = _rust_runtime_fact(rel_path, line_no, stripped, base_boundary, extra_external)`。
  - `ufact = _rust_macro_fact(rel_path, line_no, stripped, base_boundary, extra_external)`。
  - `und = _rust_dynamic_undecided(rel_path, line_no, stripped, base_boundary)`。
  - `facts_out = []`；若 `fact is not None`：`facts_out.append(fact)`；若 `ufact is not None`：`facts_out.append(ufact)`。
  - `unds_out = []`；若 `und is not None`：`unds_out.append(und)`。
  - 回傳 `[facts_out, unds_out]`。
- 例子：
  - `_scan_rust_line("a.rs", 1, "let p = env::var(\"P\").unwrap();", "app_runtime", None)` → `([fact for "P"], [])`
  - `_scan_rust_line("a.rs", 2, "  // env::var(\"P\")", "app_runtime", None)` → `[[], []]`
  - `_scan_rust_line("a.rs", 3, "let v = env::var(key);", "app_runtime", None)` → `([], [undecided dynamic_rust_env])`
  - `_scan_rust_line("a.rs", 4, "", "app_runtime", None)` → `[[], []]`

### scan_rust
- 拿到：rel_path: str, text: str, base_boundary: str = "app_runtime", extra_external: list[str] | None = None
- 交出：dict — `{"facts": list[dict], "undecided": list[dict], "partial_parse": []}` (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - 先呼叫 `_validate_scan_rust_args(rel_path, text, base_boundary, extra_external)`（讓錯誤直接往上拋）。
  - `facts = []`；`undecided = []`。
  - `for idx, raw in enumerate(text.splitlines(), start=1):` 呼叫 `_scan_rust_line(rel_path, idx, raw, base_boundary, extra_external)`，拿到 `(fs, us)`，`facts.extend(fs)`、`undecided.extend(us)`。
  - `facts.sort(key=lambda d: (d["line"], d["var"]))`；`undecided.sort(key=lambda d: (d["line"], d["kind"]))`。
  - 回傳 `{"facts": facts, "undecided": undecided, "partial_parse": []}`。
- 例子：
  - `scan_rust("src/main.rs", "let p = std::env::var(\"MY_PORT\").expect(\"port\");\n// env::var(\"SKIP\")\nlet n = env::var(name).unwrap();\n")`
    → facts = `[make_fact("MY_PORT", "app_runtime", "read", "src/main.rs", 1, 'let p = std::env::var("MY_PORT").expect("port");', required=True, source_rule="rust_env")]`（假設 `MY_PORT` 非 builtin）
    → undecided = `[make_undecided("dynamic_rust_env", "app_runtime", "src/main.rs", 3, 'let n = env::var(name).unwrap();', reason="non-literal env var name")]`
    → partial_parse = `[]`
  - `scan_rust("a.rs", "")` → `{"facts": [], "undecided": [], "partial_parse": []}`
  - `scan_rust("a.rs", "x", "b", [])` → `"facts"` 為 `[]`、`"undecided"` 為 `[]`

## Requirement Coverage
- 1: `_validate_scan_rust_args`, `scan_rust`, `_scan_rust_line`
- 2: `_rust_runtime_fact`
- 3: `_rust_macro_fact`
- 4: `_rust_dynamic_undecided`

## Scope & Boundaries
- Pure logic only; the module imports only `re`, `model`, and `rules_default`.
- No disk I/O, subprocess, or network access anywhere.
