# reader_config Design

> All external symbols (`is_nonempty_str`, `make_fact`, `make_undecided`, `split_inline_comment`, `extract_substitution_vars` from `model`; `is_builtin_var`, `is_frontend_var`, `is_override_config_path`, `is_test_path`, `classify_compose_service`, `_validate_extra_external` from `rules_default`; and internal text helpers `_dockerfile_run_reads`, `_ci_env_entries`) are imported and provided in `import.txt`.

## Shared helpers

### _validate_reader_args
- 拿到：`rel_path: object`, `text: object`, `extra_external: object | None`
- 交出：`None` (raises `ValueError` on bad input)
- 要做的事：
  - if not is_nonempty_str(rel_path): raise ValueError("rel_path must be non-empty str")
  - if not isinstance(text, str): raise ValueError("text must be str")
  - call _validate_extra_external(extra_external)
- 例子：
  - `_validate_reader_args(".env", "FOO=bar", None)` → returns None
  - `_validate_reader_args("", "FOO=bar", None)` → raises ValueError
  - `_validate_reader_args(".env", 123, None)` → raises ValueError
  - `_validate_reader_args(".env", "FOO=bar", "notalist")` → raises ValueError

### _strip_quotes
- 拿到：`s: str`
- 交出：`str` — s with matching leading/trailing single or double quotes removed
- 要做的事：
  - if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"): return s[1:-1]
  - return s
- 例子：
  - `_strip_quotes('"bar"')` → `bar`
  - `_strip_quotes("'bar'")` → `bar`
  - `_strip_quotes('bar')` → `bar`
  - `_strip_quotes('"bar')` → `"bar`

### _env_value
- 拿到：`raw_val: str`
- 交出：`str | None` — default value (None if empty or contains `${`)
- 要做的事：
  - call split_inline_comment(raw_val) → (val, _comment)
  - val = _strip_quotes(val.strip())
  - if not val or val.startswith("#") or "${" in val: return None
  - return val
- 例子：
  - `_env_value("bar")` → `bar`
  - `_env_value("bar # comment")` → `bar`
  - `_env_value('"bar"')` → `bar`
  - `_env_value("${BAR}")` → None
  - `_env_value("")` → None

### _env_boundary
- 拿到：`var: str`, `extra_external: list[str] | None`
- 交出：`str` — one of "os_builtin", "frontend_build", "app_runtime"
- 要做的事：
  - if is_builtin_var(var, extra_external): return "os_builtin"
  - if is_frontend_var(var): return "frontend_build"
  - return "app_runtime"
- 例子：
  - `_env_boundary("HOME", None)` → `os_builtin`
  - `_env_boundary("VITE_API_URL", None)` → `frontend_build`
  - `_env_boundary("DATABASE_URL", None)` → `app_runtime`

### _dockerfile_boundary
- 拿到：`var: str`, `kw: str`, `extra_external: list[str] | None`
- 交出：`str` — one of "os_builtin", "frontend_build", "container_build", "app_runtime"
- 要做的事：
  - if is_builtin_var(var, extra_external): return "os_builtin"
  - if is_frontend_var(var): return "frontend_build"
  - if kw == "ARG": return "container_build"
  - return "app_runtime"
- 例子：
  - `_dockerfile_boundary("HOME", "ENV", None)` → `os_builtin`
  - `_dockerfile_boundary("VITE_API_URL", "ENV", None)` → `frontend_build`
  - `_dockerfile_boundary("BUILD_ARG", "ARG", None)` → `container_build`
  - `_dockerfile_boundary("DATABASE_URL", "ENV", None)` → `app_runtime`

### _has_yaml_unsupported
- 拿到：`text: str`
- 交出：`bool` — True if any line (outside comments) contains YAML anchor `&name`, alias `*name`, or merge key `<<:`
- 要做的事：
  - for each line in text.split("\n"):
    - s = line.split("#", 1)[0]
    - if re.search(r"(?:^|\s)&[A-Za-z_]\w*", s): return True
    - if re.search(r"(?:^|\s)\*[A-Za-z_]\w*", s): return True
    - if re.search(r"(?:^|\s)<<:", s): return True
  - return False
- 例子：
  - `_has_yaml_unsupported("services:\n  web:\n    <<: *defaults\n")` → True
  - `_has_yaml_unsupported("services:\n  web:\n    build: .\n")` → False
  - `_has_yaml_unsupported("# &anchor\nservices:\n  web:\n    build: .\n")` → False

### _parse_env_line
- 拿到：`stripped: str` — a stripped line from a compose environment block
- 交出：`tuple[str | None, str | None]` — (key, value) or (None, None)
- 要做的事：
  - s = stripped
  - had_dash = s.startswith("- ")
  - if had_dash: s = s[2:].strip()
  - if "=" in s: k, v = s.split("=", 1); return (k.strip(), v.strip())
  - if ":" in s: k, v = s.split(":", 1); return (k.strip(), v.strip())
  - if had_dash and is_valid_env_name(s): return (s, "")
  - return (None, None)
- 例子：
  - `_parse_env_line("- FOO=bar")` → `("FOO", "bar")`
  - `_parse_env_line("FOO: bar")` → `("FOO", "bar")`
  - `_parse_env_line("- FOO: bar")` → `("FOO", "bar")`
  - `_parse_env_line("- REDIS_URL")` → `("REDIS_URL", "")`
  - `_parse_env_line("FOO")` → `(None, None)`

### _start_service
- 拿到：`state: dict`, `services: list[dict]`, `idx: int`, `stripped: str`, `indent: int`
- 交出：`dict` — `{"state": state, "services": services}` (mutates state and services, then returns both)
- 要做的事：
  - name = stripped.split(":", 1)[0].strip()
  - current = {"name": name, "line": idx, "has_build": False, "image": None, "env_lines": []}
  - services.append(current)
  - state["current"] = current
  - state["current_indent"] = indent
  - state["in_env"] = False
  - state["env_indent"] = -1
  - return {"state": state, "services": services}
- 例子：
  - `_start_service(state, services, 3, "web:", 2)` → services gets `{"name": "web", "line": 3, "has_build": False, "image": None, "env_lines": []}`

### _service_field
- 拿到：`current: dict`, `stripped: str`, `indent: int`, `state: dict`
- 交出：`dict` — `{"current": current, "state": state}` (mutates current and state, then returns both)
- 要做的事：
  - if stripped.startswith("build:"): current["has_build"] = True
  - elif stripped.startswith("image:"): val = stripped[len("image:"):].strip(); current["image"] = val if val else None
  - elif stripped.startswith("environment:"): state["in_env"] = True; state["env_indent"] = indent
  - return {"current": current, "state": state}
- 例子：
  - `_service_field(current, "build: .", 4, state)` → current["has_build"] = True
  - `_service_field(current, "image: postgres:15", 4, state)` → current["image"] = "postgres:15"
  - `_service_field(current, "environment:", 4, state)` → state["in_env"] = True, state["env_indent"] = 4

### _compose_step
- 拿到：`state: dict`, `services: list[dict]`, `idx: int`, `stripped: str`, `indent: int`
- 交出：`None` (mutates state and services)
- 要做的事：
  - if stripped.startswith("services:"): state.update({"in_services": True, "services_indent": indent}); return
  - if any((not state["in_services"], indent <= state["services_indent"])): state.update({"in_services": False, "current": None}); return
  - if any((state["current"] is None, indent <= state["current_indent"])): _start_service(state, services, idx, stripped, indent); return
  - if all((state["in_env"], indent > state["env_indent"])): state["current"]["env_lines"].append((idx, stripped)); return
  - state["in_env"] = False; _service_field(state["current"], stripped, indent, state)
- 例子：
  - `_compose_step(state, services, 1, "services:", 0)` → state["in_services"] = True
  - `_compose_step(state, services, 2, "web:", 2)` → new service started
  - `_compose_step(state, services, 3, "build: .", 4)` → current["has_build"] = True

### _parse_compose_services
- 拿到：`text: str`
- 交出：`list[dict]` — each dict has keys name, line, has_build, image, env_lines
- 要做的事：
  - services = []
  - state = {"in_services": False, "services_indent": -1, "current": None, "current_indent": -1, "in_env": False, "env_indent": -1}
  - for idx, line in enumerate(text.split("\n"), 1):
    - stripped = line.strip()
    - if not stripped or stripped.startswith("#"): continue
    - indent = len(line) - len(line.lstrip())
    - call _compose_step(state, services, idx, stripped, indent)
  - return services
- 例子：
  - `_parse_compose_services("services:\n  web:\n    build: .\n    environment:\n      - FOO=bar\n")` → `[{"name": "web", "line": 2, "has_build": True, "image": None, "env_lines": [(5, "- FOO=bar")]}]`
  - `_parse_compose_services("")` → `[]`

### _compose_service_facts
- 拿到：`svc: dict`, `rel_path: str`, `repo_name: str`, `service_owners: dict | None`, `is_override: bool`, `is_test: bool`, `facts: list[dict]`, `undecided: list[dict]`, `third_party: list[str]`
- 交出：`None` (mutates facts, undecided, third_party) (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - if is_test: cls = {"boundary": "test", "undecided": False}
  - else: cls = classify_compose_service(svc["name"], svc["has_build"], svc["image"], repo_name, service_owners)
  - boundary = cls["boundary"]
  - if cls["undecided"]: undecided.append(make_undecided("unknown_service_owner", "app_runtime", rel_path, svc["line"], f"service '{svc['name']}' image: {svc['image']}", reason="unknown compose service owner")); return
  - tp_texts = [str(svc.get("image", ""))]
  - for idx, raw in svc["env_lines"]:
    - key, val = _parse_env_line(raw)
    - if is_valid_env_name(key):
      - val_str = str(val)
      - facts.append(make_fact(key, boundary, "declare", rel_path, idx, raw, default=_env_value(val_str), service=svc["name"], is_override=is_override, source_rule="compose"))
      - tp_texts.append(val_str)
  - if boundary == "third_party_service": third_party.extend(extract_substitution_vars(" ".join(tp_texts)))
- 例子：
  - `_compose_service_facts({"name": "web", "line": 2, "has_build": True, "image": None, "env_lines": [(5, "- FOO=bar")]}, "compose.yml", "myrepo", None, False, False, facts, undecided, third_party)` → facts gets one fact with boundary "app_runtime", service "web"
  - `_compose_service_facts({"name": "db", "line": 2, "has_build": False, "image": "postgres:15", "env_lines": []}, "compose.yml", "myrepo", None, False, False, facts, undecided, third_party)` → undecided gets one entry

## Public readers

### scan_env_file
- 拿到：`rel_path: str`, `text: str`, `extra_external: list[str] | None = None`
- 交出：`dict` with keys `facts` (list[dict]), `undecided` (list), `partial_parse` (list) (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - call _validate_reader_args(rel_path, text, extra_external)
  - is_override = is_override_config_path(rel_path)
  - facts = []
  - active_re = re.compile(r"^(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=(.*)$")
  - commented_re = re.compile(r"^#\s*([A-Z][A-Z0-9_]{2,})\s*=(.*)$")
  - for idx, line in enumerate(text.split("\n"), 1):
    - stripped = line.strip()
    - if not stripped: continue
    - m = active_re.match(stripped)
    - if m: var, raw_val = m.group(1), m.group(2); default = _env_value(raw_val); boundary = _env_boundary(var, extra_external); facts.append(make_fact(var, boundary, "declare", rel_path, idx, stripped, default=default, is_override=is_override, source_rule="env_file")); continue
    - m = commented_re.match(stripped)
    - if m: var, raw_val = m.group(1), m.group(2); default = _env_value(raw_val); boundary = _env_boundary(var, extra_external); facts.append(make_fact(var, boundary, "declare_commented", rel_path, idx, stripped, default=default, is_override=is_override, source_rule="env_commented"))
  - return {"facts": facts, "undecided": [], "partial_parse": []}
- 例子：
  - `scan_env_file(".env", "FOO=bar\n# BAZ=qux\n")` → facts: [{var:"FOO", boundary:"app_runtime", role:"declare", file:".env", line:1, snippet:"FOO=bar", default:"bar", is_override:False, source_rule:"env_file"}, {var:"BAZ", boundary:"app_runtime", role:"declare_commented", file:".env", line:2, snippet:"# BAZ=qux", default:"qux", is_override:False, source_rule:"env_commented"}]
  - `scan_env_file(".env", "FOO=${BAR}\n")` → fact with default=None
  - `scan_env_file(".env", "export FOO=bar\n")` → fact with var "FOO", default "bar"
  - `scan_env_file("", "FOO=bar")` → raises ValueError

### scan_dockerfile
- 拿到：`rel_path: str`, `text: str`, `extra_external: list[str] | None = None`
- 交出：`dict` with keys `facts` (list[dict]), `undecided` (list), `partial_parse` (list) (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - call `_validate_reader_args(rel_path, text, extra_external)`
  - `pat = re.compile(r"^(ENV|ARG)\s+([A-Z][A-Z0-9_]*)(?:[=\s]+(.*))?$")`
  - `facts = []`
  - for `idx, line` in `enumerate(text.split("\n"), 1)`:
    - `stripped = line.strip()`; `m = pat.match(stripped)`
    - if `m`:
      - `kw, var = m.group(1), m.group(2)`
      - `val = _strip_quotes((m.group(3) or "").strip())` (note: does NOT call `_env_value`; Dockerfile intentionally checks `"$" in val`)
      - `default = None if any((not val, "$" in val)) else val`
      - `facts.append(make_fact(var, _dockerfile_boundary(var, kw, extra_external), "declare", rel_path, idx, stripped, default=default, source_rule=f"dockerfile_{kw}"))`
  - for `idx, var, stripped` in `_dockerfile_run_reads(text)` (extracts `$VAR`/`${VAR}` in non-ENV/ARG lines that were declared by an `ARG` in `text`):
    - `facts.append(make_fact(var, _dockerfile_boundary(var, "ARG", extra_external), "read", rel_path, idx, stripped, required=False, source_rule="dockerfile_RUN"))`
  - return `{"facts": facts, "undecided": [], "partial_parse": []}`
- 例子：
  - `scan_dockerfile("Dockerfile", "ENV FOO=bar\n")` → fact with var "FOO", boundary "app_runtime", source_rule "dockerfile_ENV"
  - `scan_dockerfile("Dockerfile", "ARG BUILD_ARG=1\n")` → fact with boundary "container_build", source_rule "dockerfile_ARG"
  - `scan_dockerfile("Dockerfile", "ENV FOO=${BAR}\n")` → fact with default=None
  - `scan_dockerfile("", "ENV FOO=bar")` → raises ValueError

### scan_compose
- 拿到：`rel_path: str`, `text: str`, `repo_name: str`, `service_owners: dict | None = None`, `extra_external: list[str] | None = None`
- 交出：`dict` with keys `facts` (list[dict]), `undecided` (list[dict]), `partial_parse` (list[dict]), `third_party_consumed` (list[str]) (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - call _validate_reader_args(rel_path, text, extra_external)
  - if not is_nonempty_str(repo_name): raise ValueError("repo_name must be non-empty str")
  - call _validate_service_owners(service_owners)
  - partial_parse = [{"path": rel_path.strip(), "reason": "yaml_anchors_or_merge_keys"}] if _has_yaml_unsupported(text) else []
  - is_override, is_test = is_override_config_path(rel_path), is_test_path(rel_path)
  - facts, undecided, third_party = [], [], []
  - for svc in _parse_compose_services(text): call _compose_service_facts(svc, rel_path, repo_name, service_owners, is_override, is_test, facts, undecided, third_party)
  - return {"facts": facts, "undecided": undecided, "partial_parse": partial_parse, "third_party_consumed": sorted(set(third_party))}
- 例子：
  - `scan_compose("compose.yml", "services:\n  web:\n    build: .\n    environment:\n      - FOO=bar\n", "myrepo")` → facts with one entry, third_party_consumed []
  - `scan_compose("compose.yml", "services:\n  web:\n    <<: *defaults\n", "myrepo")` → partial_parse has one entry
  - `scan_compose("", "services:\n", "myrepo")` → raises ValueError

### scan_ci
- 拿到：`rel_path: str`, `text: str`, `extra_external: list[str] | None = None`
- 交出：`dict` with keys `facts` (list[dict]), `undecided` (list), `partial_parse` (list) (Fact keys: `var`, `boundary`, `role`, `file`, `line`, `snippet`, `fingerprint`, `required`, `default`, `service`, `is_override`, `source_rule`; Undecided keys: `kind`, `boundary`, `file`, `line`, `snippet`, `fingerprint`, `reason`.)
- 要做的事：
  - call `_validate_reader_args(rel_path, text, extra_external)`
  - `facts = []`
  - `pat = re.compile(r"\$\{\{\s*(?:secrets|vars|env)\.([A-Z][A-Z0-9_]*)\s*\}\}")`
  - for `idx, line` in `enumerate(text.split("\n"), 1)`:
    - `stripped = line.strip()`
    - for `m` in `pat.finditer(stripped)`:
      - `var = m.group(1)`
      - `boundary = "os_builtin" if is_builtin_var(var, extra_external) else "ci"`
      - `facts.append(make_fact(var, boundary, "declare", rel_path, idx, stripped, source_rule="ci"))`
      - `facts.append(make_fact(var, boundary, "read", rel_path, idx, stripped, required=False, source_rule="ci"))`
  - for `idx, var, stripped` in `_ci_env_entries(text)`:
    - `boundary = "os_builtin" if is_builtin_var(var, extra_external) else "ci"`
    - `facts.append(make_fact(var, boundary, "declare", rel_path, idx, stripped, source_rule="ci_env"))`
    - `facts.append(make_fact(var, boundary, "read", rel_path, idx, stripped, required=False, source_rule="ci_env"))`
  - return `{"facts": facts, "undecided": [], "partial_parse": []}`
- 例子：
  - `scan_ci(".github/workflows/ci.yml", "  token: ${{ secrets.GITHUB_TOKEN }}\n")` → fact with var "GITHUB_TOKEN", boundary "ci"
  - `scan_ci(".github/workflows/ci.yml", "  x: ${{ secrets.HOME }}\n")` → fact with boundary "os_builtin"
  - `scan_ci("", "x")` → raises ValueError

## Requirement Coverage
- 1: `scan_env_file`, `_validate_reader_args`, `_env_value`, `_env_boundary`, `_strip_quotes`
- 2: `scan_dockerfile`, `_validate_reader_args`, `_dockerfile_boundary`, `_strip_quotes`
- 3: `scan_compose`, `_has_yaml_unsupported`, `_parse_compose_services`, `_compose_step`, `_start_service`, `_service_field`, `_parse_env_line`, `_compose_service_facts`
- 4: `scan_ci`, `_validate_reader_args`
