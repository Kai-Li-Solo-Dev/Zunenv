## Shared Types & Imports

`import.txt` provides:
- `ast` (stdlib) for parsing Python source.
- `is_valid_env_name`, `make_fact`, `make_undecided` from `model`.
- `is_builtin_var` from `rules_default`.

All functions accept and return ONLY JSON-serializable values. AST nodes are converted to plain descriptor dicts inside `scan_python` before being passed to helpers.

Descriptor formats:
- Expression: `{"kind": "const", "value": <scalar>}`, `{"kind": "name", "id": str}`, `{"kind": "attr", "value": desc, "attr": str}`, `{"kind": "call", "func": desc, "args": [desc], "kwargs": {str: desc}}`, `{"kind": "ellipsis"}`, `{"kind": "other"}`.
- Statement: `{"kind": "annassign", "target": desc, "annotation": str, "value": desc | None, "lineno": int}`, `{"kind": "assign", "targets": [desc], "value": desc, "lineno": int}`, `{"kind": "class", "name": str, "bases": [str], "lineno": int, "body": [stmt_desc]}`.
- Call/Subscript descriptors additionally carry `"lineno": int` and `"snippet": str`.

---

## Requirement Coverage

- **R1 — Top-level entry `scan_python`**: implemented in `scan_python` (signature, argument validation delegated to `_validate_args`, `ast.parse` + `SyntaxError` envelope, conversion/dispatch via `_collect`, sorting by `(line, var/kind)`).
- **R2 — `os.getenv` / `os.environ.get` / `os.environ.pop`**: implemented in `_extract_call` (dispatch by `_call_name`, literal check via `_literal_str`, default via `_default_from_args`, boundary via `_base_for`, undecided `dynamic_<fn>` for non-literals).
- **R3 — `os.environ[...]` Load/Store/Del**: implemented in `_extract_subscript` (guarded by `_subscript_is_os_environ`, role from `ctx`, literal key via `_literal_str`, boundary via `_base_for`, undecided `dynamic_os_environ_<role>` for non-literals).
- **R4 — Pydantic `BaseSettings` class**: implemented in `_extract_class` orchestrating `_is_basesettings`, `_extract_prefix` (env_prefix + env_nested_delimiter), `_is_field_target`/`_starts_with_classvar` filters, and `_field_fact` (required/default via `_field_call_required`, `_field_default`, `_field_has_alias`).

---

### _snippet
- 拿到：text: str, line: int
- 交出：str — the stripped source line at 1-based `line`, or `""` if out of range.
- 要做的事：split `text` by `"\n"` into `lines`; if `1 <= line <= len(lines)` return `lines[line-1].strip()`; else return `""`.
- 例子：`_snippet("a = 1\nb = 2", 2)` -> `"b = 2"`; `_snippet("a", 5)` -> `""`.

### _literal_str
- 拿到：desc: dict
- 交出：str | None
- 要做的事：if `desc.get("kind") == "const"` and `isinstance(desc.get("value"), str)` return `desc["value"]`; else return `None`.
- 例子：`_literal_str({"kind":"const","value":"FOO"})` -> `"FOO"`; `_literal_str({"kind":"const","value":1})` -> `None`; `_literal_str({"kind":"name","id":"x"})` -> `None`.

### _literal_default
- 拿到：desc: dict
- 交出：str | None
- 要做的事：if `desc.get("kind") == "const"` and `desc.get("value") is not None` return `str(desc["value"])`; else return `None`.
- 例子：`_literal_default({"kind":"const","value":5432})` -> `"5432"`; `_literal_default({"kind":"const","value":None})` -> `None`; `_literal_default({"kind":"const","value":"x"})` -> `"x"`.

### _default_from_args
- 拿到：args: list[dict]
- 交出：str | None
- 要做的事：if `len(args) >= 2` return `_literal_default(args[1])`; else return `None`.
- 例子：`_default_from_args([{"kind":"const","value":"FOO"}])` -> `None`; `_default_from_args([{"kind":"const","value":"FOO"},{"kind":"const","value":"bar"}])` -> `"bar"`.

### _call_name
- 拿到：desc: dict
- 交出：str — dotted name like `"os.getenv"`, or `""` if not resolvable.
- 要做的事：if `desc.get("kind") == "name"` return `desc.get("id","")`; if `desc.get("kind") == "attr"` compute `base = _call_name(desc.get("value",{}))` and `attr = desc.get("attr","")`, return `f"{base}.{attr}"` if `base` else `attr`; else return `""`.
- 例子：`_call_name({"kind":"name","id":"os"})` -> `"os"`; `_call_name({"kind":"attr","value":{"kind":"name","id":"os"},"attr":"getenv"})` -> `"os.getenv"`; `_call_name({"kind":"const","value":1})` -> `""`.

### _subscript_is_os_environ
- 拿到：desc: dict
- 交出：bool
- 要做的事：return `_call_name(desc.get("value", {})) == "os.environ"`.
- 例子：`_subscript_is_os_environ({"kind":"subscript","value":{"kind":"attr","value":{"kind":"name","id":"os"},"attr":"environ"},"slice":{"kind":"const","value":"X"},"ctx":"load"})` -> `True`; `_subscript_is_os_environ({"kind":"subscript","value":{"kind":"name","id":"x"},"slice":{"kind":"const","value":"X"},"ctx":"load"})` -> `False`.

### _base_for
- 拿到：var: str, base_boundary: str, extra_external: list[str] | None
- 交出：str — `"os_builtin"` if `is_builtin_var(var, extra_external)` else `base_boundary`.
- 要做的事：if `is_builtin_var(var, extra_external)` return `"os_builtin"`; else return `base_boundary`.
- 例子：`_base_for("PATH", "app_runtime", None)` -> `"os_builtin"`; `_base_for("MY_VAR", "app_runtime", None)` -> `"app_runtime"`.

### _extract_call
- 拿到：desc: dict, rel_path: str, base_boundary: str, extra_external: list[str] | None
- 交出：dict with keys `"facts"`: list[dict], `"undecided"`: list[dict] (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - `name = _call_name(desc.get("func", {}))`; `line = desc.get("lineno", 0)`; `snippet = desc.get("snippet", "")`.
  - `supported = ("os.getenv", "os.environ.get", "os.environ.pop", "os.environ.setdefault", "os.environ.__contains__")`.
  - If `name not in supported`: return `_unresolved_env_call(name, base_boundary, rel_path, line, snippet)` (imported helper in `import.txt` that emits `unresolved_{name}` undecided when `name` contains `getenv`/`environ` and `line >= 1`, else empty).
  - `args = desc.get("args", [])`; if `not args`: return `{"facts": [], "undecided": []}`.
  - `var = _literal_str(args[0])`; if `var is None`: return `{"facts": [], "undecided": [make_undecided(f"dynamic_{name}", base_boundary, rel_path, line, snippet, reason="non-literal env var name")]}`.
  - If `not is_valid_env_name(var)`: return `{"facts": [], "undecided": []}`.
  - `default = _default_from_args(args)`; `boundary = _base_for(var, base_boundary, extra_external)`; return `{"facts": [make_fact(var, boundary, "read", rel_path, line, snippet, required=False, default=default, source_rule=name)], "undecided": []}` (keep each return on one line).
- 例子：`_extract_call({"kind":"call","func":{"kind":"attr","value":{"kind":"name","id":"os"},"attr":"getenv"},"args":[{"kind":"const","value":"FOO"}],"kwargs":{},"lineno":3,"snippet":"os.getenv('FOO')"}, "app.py", "app_runtime", None)` -> `{"facts":[make_fact("FOO","app_runtime","read","app.py",3,"os.getenv('FOO')",required=False,default=None,source_rule="os.getenv")],"undecided":[]}`; `_extract_call({"kind":"call","func":{"kind":"attr","value":{"kind":"name","id":"os"},"attr":"getenv"},"args":[{"kind":"name","id":"key"}],"kwargs":{},"lineno":4,"snippet":"os.getenv(key)"}, "app.py", "app_runtime", None)` -> `{"facts":[],"undecided":[make_undecided("dynamic_os.getenv","app_runtime","app.py",4,"os.getenv(key)",reason="non-literal env var name")]}`.

### _extract_subscript
- 拿到：desc: dict, rel_path: str, base_boundary: str, extra_external: list[str] | None
- 交出：dict with keys `"facts"`: list[dict], `"undecided"`: list[dict] (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：if `not _subscript_is_os_environ(desc)`: return `{"facts": [], "undecided": []}`; `role = "write" if desc.get("ctx") in ("store", "del") else "read"`; `key = _literal_str(desc.get("slice", {}))`; `line, snippet = desc.get("lineno", 0), desc.get("snippet", "")`; if `key is None`: return `{"facts": [], "undecided": [make_undecided(f"dynamic_os_environ_{role}", base_boundary, rel_path, line, snippet, reason="non-literal subscript key")]}`; if `not is_valid_env_name(key)`: return `{"facts": [], "undecided": []}`; `boundary = _base_for(key, base_boundary, extra_external)`; `req = True if role == "read" else None`; return `{"facts": [make_fact(key, boundary, role, rel_path, line, snippet, required=req, source_rule="os.environ[]")], "undecided": []}` (keep each return on one line).
- 例子：`_extract_subscript({"kind":"subscript","value":{"kind":"attr","value":{"kind":"name","id":"os"},"attr":"environ"},"slice":{"kind":"const","value":"DB_URL"},"ctx":"load","lineno":5,"snippet":"os.environ['DB_URL']"}, "app.py", "app_runtime", None)` -> `{"facts":[make_fact("DB_URL","app_runtime","read","app.py",5,"os.environ['DB_URL']",required=True,default=None,source_rule="os.environ[]")],"undecided":[]}`; `_extract_subscript({"kind":"subscript","value":{"kind":"attr","value":{"kind":"name","id":"os"},"attr":"environ"},"slice":{"kind":"const","value":"DB_URL"},"ctx":"store","lineno":6,"snippet":"os.environ['DB_URL'] = x"}, "app.py", "app_runtime", None)` -> `{"facts":[make_fact("DB_URL","app_runtime","write","app.py",6,"os.environ['DB_URL'] = x",required=None,default=None,source_rule="os.environ[]")],"undecided":[]}`.

### _find_class_config
- 拿到：body: list[dict]
- 交出：dict | None — the `model_config` assign descriptor or nested `Config` class descriptor (keys: `kind`, `name`, `bases`, `lineno`, `body`, `targets`, `value`)
- 要做的事：for `stmt` in `body`: if `stmt.get("kind") == "assign" and {"kind": "name", "id": "model_config"} in stmt.get("targets", [])`: return `stmt`; if `stmt.get("kind") == "class" and stmt.get("name") == "Config"`: return `stmt`; return `None`.
- 例子：`_find_class_config([{"kind":"assign","targets":[{"kind":"name","id":"model_config"}],"value":{"kind":"call"}}])` -> the assign dict; `_find_class_config([])` -> `None`.

### _find_config_call
- 拿到：stmt: dict
- 交出：dict | None (keys: `kind`, `func`, `args`, `kwargs`, `lineno`, `snippet`)
- 要做的事：val = stmt.get("value"); if `stmt.get("kind") == "assign" and isinstance(val, dict) and val.get("kind") == "call"`: return `val`; return `None`.
- 例子：`_find_config_call({"kind":"assign","value":{"kind":"call","func":{"kind":"name","id":"SettingsConfigDict"}}})` -> the call dict; `_find_config_call({"kind":"assign","value":{"kind":"const","value":1}})` -> `None`.

### _kwarg_str
- 拿到：call: dict, key: str
- 交出：str | None
- 要做的事：compute `kw = call.get("kwargs", {}).get(key)`; if `kw is None` return `None`; return `_literal_str(kw)`.
- 例子：`_kwarg_str({"kwargs":{"env_prefix":{"kind":"const","value":"APP_"}}}, "env_prefix")` -> `"APP_"`; `_kwarg_str({"kwargs":{}}, "env_prefix")` -> `None`.

### _has_kwarg
- 拿到：call: dict, key: str
- 交出：bool
- 要做的事：return `key in call.get("kwargs", {})`.
- 例子：`_has_kwarg({"kwargs":{"env_nested_delimiter":{}}}, "env_nested_delimiter")` -> `True`; `_has_kwarg({"kwargs":{}}, "x")` -> `False`.

### _has_nested_delimiter
- 拿到：call: dict
- 交出：bool
- 要做的事：return `_has_kwarg(call, "env_nested_delimiter")`.
- 例子：`_has_nested_delimiter({"kwargs":{"env_nested_delimiter":{}}})` -> `True`; `_has_nested_delimiter({"kwargs":{}})` -> `False`.

### _prefix_from_config_call
- 拿到：call: dict
- 交出：str — `env_prefix` value or `""`
- 要做的事：compute `v = _kwarg_str(call, "env_prefix")`; return `v` if `v is not None` else `""`.
- 例子：`_prefix_from_config_call({"kwargs":{"env_prefix":{"kind":"const","value":"APP_"}}})` -> `"APP_"`; `_prefix_from_config_call({"kwargs":{}})` -> `""`.

### _prefix_from_config_class
- 拿到：cls: dict
- 交出：str
- 要做的事：for `stmt` in `cls.get("body", [])`: if `stmt.get("kind") == "assign" and {"kind": "name", "id": "env_prefix"} in stmt.get("targets", [])`: return `_literal_str(stmt.get("value", {})) or ""`; return `""`.
- 例子：`_prefix_from_config_class({"body":[{"kind":"assign","targets":[{"kind":"name","id":"env_prefix"}],"value":{"kind":"const","value":"APP_"}}]})` -> `"APP_"`; `_prefix_from_config_class({"body":[]})` -> `""`.

### _extract_prefix
- 拿到：cls: dict
- 交出：tuple[str, bool] — `(prefix, has_nested_delimiter)`
- 要做的事：compute `cfg = _find_class_config(cls.get("body", []))`; if `cfg is None` return `("", False)`; if `cfg.get("kind") == "class"` return `(_prefix_from_config_class(cfg), False)`; compute `call = _find_config_call(cfg)`; if `call is None` return `("", False)`; return `(_prefix_from_config_call(call), _has_nested_delimiter(call))`.
- 例子：`_extract_prefix({"body":[{"kind":"assign","targets":[{"kind":"name","id":"model_config"}],"value":{"kind":"call","func":{"kind":"name","id":"SettingsConfigDict"},"kwargs":{"env_prefix":{"kind":"const","value":"APP_"}}}}]})` -> `("APP_", False)`; `_extract_prefix({"body":[]})` -> `("", False)`.

### _is_basesettings
- 拿到：cls: dict
- 交出：bool
- 要做的事：return `"BaseSettings" in cls.get("bases", [])`.
- 例子：`_is_basesettings({"bases":["BaseSettings"]})` -> `True`; `_is_basesettings({"bases":["BaseModel"]})` -> `False`.

### _starts_with_classvar
- 拿到：stmt: dict
- 交出：bool
- 要做的事：return `"ClassVar" in stmt.get("annotation", "")`.
- 例子：`_starts_with_classvar({"annotation":"ClassVar[int]"})` -> `True`; `_starts_with_classvar({"annotation":"str"})` -> `False`.

### _is_field_target
- 拿到：stmt: dict
- 交出：bool
- 要做的事：compute `target = stmt.get("target", {})`; if `target.get("kind") != "name"` return `False`; compute `name = target.get("id", "")`; return `not name.startswith("_") and name != "model_config"`.
- 例子：`_is_field_target({"target":{"kind":"name","id":"db_url"}})` -> `True`; `_is_field_target({"target":{"kind":"name","id":"_private"}})` -> `False`; `_is_field_target({"target":{"kind":"name","id":"model_config"}})` -> `False`.

### _has_field_default_kw
- 拿到：call: dict
- 交出：bool
- 要做的事：return `_has_kwarg(call, "default") or _has_kwarg(call, "default_factory")`.
- 例子：`_has_field_default_kw({"kwargs":{"default":{}}})` -> `True`; `_has_field_default_kw({"kwargs":{"default_factory":{}}})` -> `True`; `_has_field_default_kw({"kwargs":{}})` -> `False`.

### _first_arg_is_ellipsis
- 拿到：call: dict
- 交出：bool
- 要做的事：compute `args = call.get("args", [])`; if `not args` return `False`; return `args[0].get("kind") == "ellipsis"`.
- 例子：`_first_arg_is_ellipsis({"args":[{"kind":"ellipsis"}]})` -> `True`; `_first_arg_is_ellipsis({"args":[{"kind":"const","value":1}]})` -> `False`; `_first_arg_is_ellipsis({"args":[]})` -> `False`.

### _is_field_call
- 拿到：desc: dict
- 交出：bool
- 要做的事：return `desc.get("kind") == "call" and _call_name(desc.get("func", {})) == "Field"`.
- 例子：`_is_field_call({"kind":"call","func":{"kind":"name","id":"Field"}})` -> `True`; `_is_field_call({"kind":"const","value":1})` -> `False`.

### _field_call_required
- 拿到：call: dict
- 交出：bool
- 要做的事：if `_has_field_default_kw(call)` return `False`; if `call.get("args")` and `not _first_arg_is_ellipsis(call)` return `False`; return `True`.
- 例子：`_field_call_required({"args":[],"kwargs":{}})` -> `True`; `_field_call_required({"args":[{"kind":"ellipsis"}],"kwargs":{}})` -> `True`; `_field_call_required({"args":[{"kind":"const","value":"x"}],"kwargs":{}})` -> `False`; `_field_call_required({"args":[],"kwargs":{"default":{"kind":"const","value":"x"}}})` -> `False`.

### _field_default
- 拿到：call: dict
- 交出：str | None
- 要做的事：compute `kw = call.get("kwargs", {}).get("default")`; if `kw is not None` return `_literal_default(kw)`; compute `args = call.get("args", [])`; if `not args` return `None`; if `_first_arg_is_ellipsis(call)` return `None`; return `_literal_default(args[0])`.
- 例子：`_field_default({"args":[],"kwargs":{"default":{"kind":"const","value":5}}})` -> `"5"`; `_field_default({"args":[{"kind":"const","value":"x"}],"kwargs":{}})` -> `"x"`; `_field_default({"args":[{"kind":"ellipsis"}],"kwargs":{}})` -> `None`.

### _field_has_alias
- 拿到：call: dict
- 交出：bool
- 要做的事：return `_has_kwarg(call, "alias") or _has_kwarg(call, "validation_alias")`.
- 例子：`_field_has_alias({"kwargs":{"alias":{}}})` -> `True`; `_field_has_alias({"kwargs":{"validation_alias":{}}})` -> `True`; `_field_has_alias({"kwargs":{}})` -> `False`.

### _field_fact
- 拿到：stmt: dict, prefix: str, snippet: str, rel_path: str, base_boundary: str, extra_external: list[str] | None
- 交出：dict with keys `"facts"`: list[dict], `"undecided"`: list[dict] (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - `name = stmt.get("target", {}).get("id", "")`; `env_name = (prefix + name).upper()`; `value = stmt.get("value")`; `line = stmt.get("lineno", 0)`.
  - `required, default = False, None`.
  - If `value is None`: `required = True`.
  - Elif `value.get("kind") == "const"`: `default = None if value.get("value") is None else str(value.get("value"))`.
  - Elif `_is_field_call(value)`:
    - `required, default = _field_call_required(value), _field_default(value)`.
    - `env_name = _resolve_field_alias(value, env_name)` (imported helper in `import.txt`: returns `env_name` if no alias, the valid literal string alias if present, or `None` for non-string/invalid alias).
    - If `env_name is None`: return `{"facts": [], "undecided": [make_undecided("pydantic_field_alias", base_boundary, rel_path, line, snippet, reason="field alias")]}`.
  - `boundary = _base_for(env_name, base_boundary, extra_external)`.
  - Return `{"facts": [make_fact(env_name, boundary, "read", rel_path, line, snippet, required=required, default=default, source_rule="pydantic_base_settings")], "undecided": []}` (keep each return on one line).
- 例子：`_field_fact({"kind":"annassign","target":{"kind":"name","id":"db_url"},"annotation":"str","value":None,"lineno":10}, "APP_", "db_url: str", "app.py", "app_runtime", None)` -> `{"facts":[make_fact("APP_DB_URL","app_runtime","read","app.py",10,"db_url: str",required=True,default=None,source_rule="pydantic_base_settings")],"undecided":[]}`; `_field_fact({"kind":"annassign","target":{"kind":"name","id":"port"},"annotation":"int","value":{"kind":"call","func":{"kind":"name","id":"Field"},"args":[{"kind":"ellipsis"}],"kwargs":{"alias":{"kind":"const","value":"PORT_X"}}},"lineno":11}, "SVC_", "port: int = Field(..., alias='PORT_X')", "app.py", "app_runtime", None)` -> `{"facts":[make_fact("PORT_X","app_runtime","read","app.py",11,"port: int = Field(..., alias='PORT_X')",required=True,default=None,source_rule="pydantic_base_settings")],"undecided":[]}`.

### _extract_class
- 拿到：cls: dict, rel_path: str, base_boundary: str, extra_external: list[str] | None, text: str
- 交出：dict with keys `"facts"`: list[dict], `"undecided"`: list[dict] (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - if `not _is_basesettings(cls)` return `{"facts":[],"undecided":[]}`.
  - `prefix, has_nested = _extract_prefix(cls)`; `line = cls.get("lineno", 0)`.
  - `undecided = [make_undecided("pydantic_nested_settings", base_boundary, rel_path, line, _snippet(text, line), reason="nested env delimiter")] if has_nested else []`.
  - `facts = []`.
  - for `stmt` in `cls.get("body", [])`: if `all((stmt.get("kind") == "annassign", _is_field_target(stmt), not _starts_with_classvar(stmt)))`: `r = _field_fact(stmt, prefix, _snippet(text, stmt.get("lineno",0)), rel_path, base_boundary, extra_external)`; `facts.extend(r.get("facts", []))`; `undecided.extend(r.get("undecided", []))`.
  - Return `{"facts":facts,"undecided":undecided}`.
- 例子：`_extract_class({"kind":"class","name":"S","bases":["BaseSettings"],"lineno":5,"body":[{"kind":"annassign","target":{"kind":"name","id":"db_url"},"annotation":"str","value":None,"lineno":6}]}, "app.py", "app_runtime", None, "class S(BaseSettings):\n    db_url: str")` -> `{"facts":[make_fact("DB_URL","app_runtime","read","app.py",6,"db_url: str",required=True,default=None,source_rule="pydantic_base_settings")],"undecided":[]}`.

### _collect
- 拿到：items: list[dict], kind: str, text: str, rel_path: str, base_boundary: str, extra_external: list[str] | None
- 交出：dict with keys `"facts"`: list[dict], `"undecided"`: list[dict] (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - `facts = []`, `undecided = []`.
  - for `it` in `items`:
    - if `kind == "call"`: `r = _extract_call(it, rel_path, base_boundary, extra_external)`.
    - elif `kind == "subscript"`: `r = _extract_subscript(it, rel_path, base_boundary, extra_external)`.
    - else: `r = _extract_class(it, rel_path, base_boundary, extra_external, text)`.
    - `facts.extend(r.get("facts", []))`; `undecided.extend(r.get("undecided", []))`.
  - Return `{"facts":facts,"undecided":undecided}`.
- 例子：`_collect([], "call", "", "app.py", "app_runtime", None)` -> `{"facts":[],"undecided":[]}`; `_collect([{"kind":"call","func":{"kind":"name","id":"os.getenv"},"args":[{"kind":"const","value":"FOO"}],"kwargs":{},"lineno":2,"snippet":"os.getenv('FOO')"}], "call", "", "app.py", "app_runtime", None)` -> `{"facts":[make_fact("FOO","app_runtime","read","app.py",2,"os.getenv('FOO')",required=False,default=None,source_rule="os.getenv")],"undecided":[]}`.

### _validate_args
- 拿到：rel_path: object, text: object, base_boundary: object, extra_external: object
- 交出：None
- 要做的事：
  - `require(is_nonempty_str(rel_path), "rel_path must be non-empty str")`.
  - `require(isinstance(text, str), "text must be str")`.
  - `require(is_nonempty_str(base_boundary), "base_boundary must be non-empty str")`.
  - `_validate_extra_external(extra_external)`.
  - Return `None`.
- 例子：`_validate_args("app.py","", "app_runtime", None)` -> `None`; `_validate_args("", "", "app_runtime", None)` -> raises `ValueError`; `_validate_args("app.py", "", "app_runtime", "x")` -> raises `ValueError`.

### scan_python
- 拿到：rel_path: str, text: str, base_boundary: str = "app_runtime", extra_external: list[str] | None = None
- 交出：dict with keys `"facts"`: list[dict], `"undecided"`: list[dict], `"partial_parse"`: list[dict] (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - `_validate_args(rel_path, text, base_boundary, extra_external)`.
  - `try: tree = ast.parse(text)`; on `SyntaxError`: return `{"facts":[], "undecided":[make_undecided("python_syntax_error", base_boundary, rel_path, 1, "SyntaxError", reason="failed to parse Python AST")], "partial_parse":[{"path": rel_path.strip(), "reason": "python_syntax_error"}]}`.
  - `calls, subs, classes = _ast_extract_all(tree, text)` (imported helper in `import.txt` resolves `from os import getenv, environ` / `import os as o` aliases to canonical `os.getenv`/`os.environ`, maps `"X" in os.environ` to `os.environ.__contains__`, and converts AST nodes to plain descriptor dicts).
  - `r1 = _collect(calls, "call", text, rel_path, base_boundary, extra_external)`; `r2 = _collect(subs, "subscript", text, rel_path, base_boundary, extra_external)`; `r3 = _collect(classes, "class", text, rel_path, base_boundary, extra_external)`.
  - `facts = sorted(r1["facts"] + r2["facts"] + r3["facts"], key=lambda f: (f.get("line", 0), f.get("var", "")))`.
  - `undecided = sorted(r1["undecided"] + r2["undecided"] + r3["undecided"], key=lambda u: (u.get("line", 0), u.get("kind", "")))`.
  - Return `{"facts": facts, "undecided": undecided, "partial_parse": []}` (keep each return dict and make_undecided call on a single line).
- 例子：`scan_python("app.py", "import os\nos.getenv('FOO')")` -> `{"facts":[make_fact("FOO","app_runtime","read","app.py",2,"os.getenv('FOO')",required=False,default=None,source_rule="os.getenv")],"undecided":[],"partial_parse":[]}`; `scan_python("app.py", "def (")` -> `{"facts":[],"undecided":[make_undecided("python_syntax_error","app_runtime","app.py",1,"SyntaxError",reason="failed to parse Python AST")],"partial_parse":[{"path":"app.py","reason":"python_syntax_error"}]}`; `scan_python("", "x = 1")` -> raises `ValueError`.

## Requirement Coverage
- 1: scan_python, _validate_args, _snippet, _collect
- 2: _extract_call, _call_name, _literal_str, _literal_default, _default_from_args, _base_for
- 3: _extract_subscript, _subscript_is_os_environ, _literal_str, _base_for
- 4: _extract_class, _is_basesettings, _extract_prefix, _prefix_from_config_call, _prefix_from_config_class, _find_class_config, _find_config_call, _kwarg_str, _has_kwarg, _has_nested_delimiter, _starts_with_classvar, _is_field_target, _has_field_default_kw, _first_arg_is_ellipsis, _is_field_call, _field_call_required, _field_default, _field_has_alias, _field_fact
