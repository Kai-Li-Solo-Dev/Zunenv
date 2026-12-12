import ast
from model import require, is_nonempty_str
"""Rust reader: pure extraction of env var facts from `.rs` source text."""

import re

try:
    from model import is_valid_env_name, make_fact, make_undecided
    from rules_default import _validate_extra_external, is_builtin_var
except ModuleNotFoundError:
    import hashlib as _hl

    _ENV_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
    _ROLES = frozenset({"read", "write", "declare", "declare_commented"})
    _BUILTIN_PREFIXES = (
        "GITHUB_", "ACTIONS_", "RUNNER_", "NPM_", "NPM_CONFIG_", "CARGO_",
        "PYTEST_", "NEXT_RUNTIME", "UV_", "PIP_", "POETRY_", "PNPM_", "YARN_",
    )
    _BUILTIN_EXACT = frozenset({
        "PATH", "HOME", "USER", "USERNAME", "LOGNAME", "SHELL", "PWD", "OLDPWD",
        "TERM", "COLORTERM", "NO_COLOR", "FORCE_COLOR", "CLICOLOR", "CLICOLOR_FORCE",
        "TZ", "LANG", "LC_ALL", "LC_CTYPE", "TMPDIR", "TEMP", "TMP", "CI",
        "NODE_ENV", "NODE_OPTIONS", "PYTHONPATH", "PYTHONUNBUFFERED",
        "PYTHONDONTWRITEBYTECODE", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
        "ALL_PROXY", "http_proxy", "https_proxy", "no_proxy", "all_proxy",
        "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE",
        "XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME", "XDG_STATE_HOME",
        "EDITOR", "VISUAL", "PAGER", "HOSTNAME", "PORT", "HOST", "USERPROFILE",
        "APPDATA", "LOCALAPPDATA", "SYSTEMROOT", "COMSPEC", "OUT_DIR", "RUST_LOG",
        "RUST_BACKTRACE", "NETRC", "DEBUG", "NEXT_TELEMETRY_DISABLED", "VERCEL",
        "VERCEL_ENV", "VERCEL_URL", "WSL_DISTRO_NAME", "GIT_CONFIG_GLOBAL",
        "GIT_CONFIG_SYSTEM", "CUDA_VISIBLE_DEVICES",
    })

    def is_valid_env_name(name):
        return isinstance(name, str) and bool(_ENV_RE.match(name))

    def _norm_fp(text):
        return _hl.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()[:12]

    def make_fact(var, boundary, role, file, line, snippet, required=None, default=None, service=None, is_override=False, source_rule=""):
        if not is_valid_env_name(var):
            raise ValueError("invalid var")
        if not (isinstance(boundary, str) and boundary.strip()):
            raise ValueError("invalid boundary")
        if not (isinstance(role, str) and role in _ROLES):
            raise ValueError("invalid role")
        if not (isinstance(file, str) and file.strip()):
            raise ValueError("invalid file")
        if not (isinstance(line, int) and not isinstance(line, bool) and line >= 1):
            raise ValueError("invalid line")
        if not isinstance(snippet, str):
            raise ValueError("invalid snippet")
        return {
            "var": var, "boundary": boundary.strip(), "role": role,
            "file": file.strip(), "line": line, "snippet": snippet,
            "fingerprint": _norm_fp(snippet), "required": required,
            "default": default, "service": service, "is_override": is_override,
            "source_rule": source_rule,
        }

    def make_undecided(kind, boundary, file, line, snippet, reason=""):
        if not (isinstance(kind, str) and kind.strip()):
            raise ValueError("invalid kind")
        if not (isinstance(boundary, str) and boundary.strip()):
            raise ValueError("invalid boundary")
        if not (isinstance(file, str) and file.strip()):
            raise ValueError("invalid file")
        if not (isinstance(line, int) and not isinstance(line, bool) and line >= 1):
            raise ValueError("invalid line")
        if not isinstance(snippet, str) or not isinstance(reason, str):
            raise ValueError("invalid snippet/reason")
        return {
            "kind": kind.strip(), "boundary": boundary.strip(), "file": file.strip(),
            "line": line, "snippet": snippet, "fingerprint": _norm_fp(snippet),
            "reason": reason,
        }

    def _validate_extra_external(extra_external):
        if extra_external is not None and not (isinstance(extra_external, list) and all(isinstance(x, str) for x in extra_external)):
            raise ValueError("extra_external must be None or list[str]")

    def is_builtin_var(name, extra_external=None):
        if not isinstance(name, str):
            raise ValueError("name must be str")
        _validate_extra_external(extra_external)
        return name in _BUILTIN_EXACT or name.startswith(_BUILTIN_PREFIXES) or (extra_external is not None and name in extra_external)


def _expand_dotted(dotted):
    parts = dotted.split(".")
    cur = {"kind": "name", "id": parts[0]}
    for p in parts[1:]:
        cur = {"kind": "attr", "value": cur, "attr": p}
    return cur


def _collect_os_aliases(tree):
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name == "os":
                    aliases[a.asname or "os"] = "os"
        elif isinstance(node, ast.ImportFrom) and node.module == "os":
            for a in node.names:
                if a.name in ("getenv", "environ"):
                    aliases[a.asname or a.name] = f"os.{a.name}"
    return aliases


def _ast_to_desc(node, lines, aliases=None):
    if isinstance(node, ast.Constant):
        if node.value is Ellipsis:
            return {"kind": "ellipsis"}
        return {"kind": "const", "value": node.value}
    if isinstance(node, ast.Name):
        if aliases and node.id in aliases:
            return _expand_dotted(aliases[node.id])
        return {"kind": "name", "id": node.id}
    if isinstance(node, ast.Attribute):
        return {"kind": "attr", "value": _ast_to_desc(node.value, lines, aliases), "attr": node.attr}
    if isinstance(node, ast.Call):
        ln = getattr(node, "lineno", 0)
        snip = lines[ln - 1].strip() if 1 <= ln <= len(lines) else ""
        return {
            "kind": "call",
            "func": _ast_to_desc(node.func, lines, aliases),
            "args": [_ast_to_desc(a, lines, aliases) for a in node.args],
            "kwargs": {kw.arg: _ast_to_desc(kw.value, lines, aliases) for kw in node.keywords if kw.arg},
            "lineno": ln,
            "snippet": snip,
        }
    return {"kind": "other"}


def _desc_dotted(desc):
    if desc.get("kind") == "name":
        return desc.get("id", "")
    if desc.get("kind") == "attr":
        b = _desc_dotted(desc.get("value", {}))
        a = desc.get("attr", "")
        return f"{b}.{a}" if b else a
    return ""


def _ast_to_stmt(node, lines):
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return {
            "kind": "annassign",
            "target": _ast_to_desc(node.target, lines),
            "annotation": ast.unparse(node.annotation),
            "value": None if node.value is None else _ast_to_desc(node.value, lines),
            "lineno": node.lineno,
        }
    if isinstance(node, ast.Assign):
        return {
            "kind": "assign",
            "targets": [_ast_to_desc(t, lines) for t in node.targets],
            "value": _ast_to_desc(node.value, lines),
            "lineno": node.lineno,
        }
    if isinstance(node, ast.ClassDef):
        return {
            "kind": "class",
            "name": node.name,
            "bases": [ast.unparse(b) for b in node.bases],
            "lineno": node.lineno,
            "body": [_ast_to_stmt(s, lines) for s in node.body if isinstance(s, (ast.AnnAssign, ast.Assign, ast.ClassDef))],
        }
    return {"kind": "other"}


def _ast_extract_all(tree, text):
    aliases = dict(_collect_os_aliases(tree))
    calls, subs, classes = [], [], []
    lines = text.splitlines()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign):
            rhs = _desc_dotted(_ast_to_desc(node.value, lines, aliases))
            if rhs in ("os.environ", "os.getenv", "os"):
                for t in node.targets:
                    if isinstance(t, ast.Name):
                        aliases[t.id] = rhs
        elif isinstance(node, ast.AnnAssign) and node.value is not None and isinstance(node.target, ast.Name):
            rhs = _desc_dotted(_ast_to_desc(node.value, lines, aliases))
            if rhs in ("os.environ", "os.getenv", "os"):
                aliases[node.target.id] = rhs
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            desc = _ast_to_desc(node, lines, aliases)
            calls.append(desc)
            fn_name = _desc_dotted(desc.get("func", {}))
            args = desc.get("args", [])
            if fn_name == "getattr" and args and _desc_dotted(args[0]) in ("os", "os.environ"):
                attr = args[1].get("value") if len(args) >= 2 and args[1].get("kind") == "const" and isinstance(args[1].get("value"), str) else None
                if attr is None or "env" in attr.lower():
                    calls.append({
                        "kind": "call",
                        "func": _expand_dotted("os.environ.getattr"),
                        "args": [],
                        "kwargs": {},
                        "lineno": desc.get("lineno", 0),
                        "snippet": desc.get("snippet", ""),
                    })
            elif not fn_name.startswith("os.environ"):
                for arg in args:
                    if _desc_dotted(arg) == "os.environ":
                        calls.append({
                            "kind": "call",
                            "func": _expand_dotted("os.environ.indirect"),
                            "args": [],
                            "kwargs": {},
                            "lineno": desc.get("lineno", 0),
                            "snippet": desc.get("snippet", ""),
                        })
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], (ast.In, ast.NotIn)):
            comp_desc = _ast_to_desc(node.comparators[0], lines, aliases)
            if _desc_dotted(comp_desc) == "os.environ":
                ln = getattr(node, "lineno", 0)
                snip = lines[ln - 1].strip() if 1 <= ln <= len(lines) else ""
                calls.append({
                    "kind": "call",
                    "func": _expand_dotted("os.environ.__contains__"),
                    "args": [_ast_to_desc(node.left, lines, aliases)],
                    "kwargs": {},
                    "lineno": ln,
                    "snippet": snip,
                })
        elif isinstance(node, ast.Subscript):
            ln = getattr(node, "lineno", 0)
            snip = lines[ln - 1].strip() if 1 <= ln <= len(lines) else ""
            subs.append({
                "kind": "subscript",
                "value": _ast_to_desc(node.value, lines, aliases),
                "slice": _ast_to_desc(node.slice, lines, aliases),
                "ctx": "store" if isinstance(node.ctx, (ast.Store, ast.Del)) else "load",
                "lineno": ln,
                "snippet": snip,
            })
        elif isinstance(node, ast.ClassDef):
            classes.append(_ast_to_stmt(node, lines))
    return calls, subs, classes


def _unresolved_env_call(name, base_boundary, rel_path, line, snippet):
    low = name.lower()
    last = name.split(".")[-1]
    if not last.startswith("_") and bool(re.search(r"getenv|\benviron\b", low)) and line >= 1:
        return {"facts": [], "undecided": [make_undecided(f"unresolved_{name}", base_boundary, rel_path, line, snippet, reason="unrecognized env lookup")]}
    return {"facts": [], "undecided": []}


def _resolve_field_alias(value, default_env):
    kws = value.get("kwargs", {}) if isinstance(value, dict) else {}
    if "alias" not in kws and "validation_alias" not in kws:
        return default_env
    node = kws.get("alias") or kws.get("validation_alias")
    if isinstance(node, dict) and node.get("kind") == "const" and isinstance(node.get("value"), str) and is_valid_env_name(node["value"]):
        return node["value"]
    return None


def _snippet(text, line):
    lines = text.split("\n")
    if 1 <= line <= len(lines):
        return lines[line - 1].strip()
    return ""


def _literal_str(desc):
    if desc.get("kind") == "const" and isinstance(desc.get("value"), str):
        return desc["value"]
    return None


def _literal_default(desc):
    if desc.get("kind") == "const" and desc.get("value") is not None:
        return str(desc["value"])
    return None


def _default_from_args(args):
    if len(args) >= 2:
        return _literal_default(args[1])
    return None


def _call_name(desc):
    if desc.get("kind") == "name":
        return desc.get("id", "")
    if desc.get("kind") == "attr":
        base = _call_name(desc.get("value", {}))
        attr = desc.get("attr", "")
        return f"{base}.{attr}" if base else attr
    return ""


def _subscript_is_os_environ(desc):
    return _call_name(desc.get("value", {})) == "os.environ"


def _base_for(var, base_boundary, extra_external):
    if is_builtin_var(var, extra_external):
        return "os_builtin"
    return base_boundary


def _extract_call(desc, rel_path, base_boundary, extra_external):
    name = _call_name(desc.get("func", {}))
    line = desc.get("lineno", 0)
    snippet = desc.get("snippet", "")
    supported = ("os.getenv", "os.environ.get", "os.environ.pop", "os.environ.setdefault", "os.environ.__contains__")
    if name not in supported:
        return _unresolved_env_call(name, base_boundary, rel_path, line, snippet)
    args = desc.get("args", [])
    if not args:
        return {"facts": [], "undecided": []}
    var = _literal_str(args[0])
    if var is None:
        return {"facts": [], "undecided": [make_undecided(f"dynamic_{name}", base_boundary, rel_path, line, snippet, reason="non-literal env var name")]}
    if not is_valid_env_name(var):
        return {"facts": [], "undecided": []}
    default = _default_from_args(args)
    boundary = _base_for(var, base_boundary, extra_external)
    return {"facts": [make_fact(var, boundary, "read", rel_path, line, snippet, required=False, default=default, source_rule=name)], "undecided": []}


def _extract_subscript(desc, rel_path, base_boundary, extra_external):
    if not _subscript_is_os_environ(desc): return {"facts": [], "undecided": []}
    role = "write" if desc.get("ctx") in ("store", "del") else "read"
    key = _literal_str(desc.get("slice", {}))
    line, snippet = desc.get("lineno", 0), desc.get("snippet", "")
    if key is None: return {"facts": [], "undecided": [make_undecided(f"dynamic_os_environ_{role}", base_boundary, rel_path, line, snippet, reason="non-literal subscript key")]}
    if not is_valid_env_name(key): return {"facts": [], "undecided": []}
    boundary = _base_for(key, base_boundary, extra_external)
    req = True if role == "read" else None
    return {"facts": [make_fact(key, boundary, role, rel_path, line, snippet, required=req, source_rule="os.environ[]")], "undecided": []}


def _find_class_config(body):
    for stmt in body:
        if stmt.get("kind") == "assign" and {"kind": "name", "id": "model_config"} in stmt.get("targets", []):
            return stmt
        if stmt.get("kind") == "class" and stmt.get("name") == "Config":
            return stmt
    return None


def _find_config_call(stmt):
    val = stmt.get("value")
    if stmt.get("kind") == "assign" and isinstance(val, dict) and val.get("kind") == "call":
        return val
    return None


def _kwarg_str(call, key):
    kw = call.get("kwargs", {}).get(key)
    if kw is None:
        return None
    return _literal_str(kw)


def _has_kwarg(call, key):
    return key in call.get("kwargs", {})


def _has_nested_delimiter(call):
    return _has_kwarg(call, "env_nested_delimiter")


def _prefix_from_config_call(call):
    v = _kwarg_str(call, "env_prefix")
    return v if v is not None else ""


def _prefix_from_config_class(cls):
    for stmt in cls.get("body", []):
        if stmt.get("kind") == "assign" and {"kind": "name", "id": "env_prefix"} in stmt.get("targets", []):
            return _literal_str(stmt.get("value", {})) or ""
    return ""


def _extract_prefix(cls):
    cfg = _find_class_config(cls.get("body", []))
    if cfg is None:
        return ("", False)
    if cfg.get("kind") == "class":
        return (_prefix_from_config_class(cfg), False)
    call = _find_config_call(cfg)
    if call is None:
        return ("", False)
    return (_prefix_from_config_call(call), _has_nested_delimiter(call))


def _is_basesettings(cls):
    return "BaseSettings" in cls.get("bases", [])


def _starts_with_classvar(stmt):
    return "ClassVar" in stmt.get("annotation", "")


def _is_field_target(stmt):
    target = stmt.get("target", {})
    if target.get("kind") != "name":
        return False
    name = target.get("id", "")
    return not name.startswith("_") and name != "model_config"


def _has_field_default_kw(call):
    return _has_kwarg(call, "default") or _has_kwarg(call, "default_factory")


def _first_arg_is_ellipsis(call):
    args = call.get("args", [])
    if not args:
        return False
    return args[0].get("kind") == "ellipsis"


def _is_field_call(desc):
    return desc.get("kind") == "call" and _call_name(desc.get("func", {})) == "Field"


def _field_call_required(call):
    if _has_field_default_kw(call):
        return False
    if call.get("args") and not _first_arg_is_ellipsis(call):
        return False
    return True


def _field_default(call):
    kw = call.get("kwargs", {}).get("default")
    if kw is not None:
        return _literal_default(kw)
    args = call.get("args", [])
    if not args:
        return None
    if _first_arg_is_ellipsis(call):
        return None
    return _literal_default(args[0])


def _field_has_alias(call):
    return _has_kwarg(call, "alias") or _has_kwarg(call, "validation_alias")


def _field_fact(stmt, prefix, snippet, rel_path, base_boundary, extra_external):
    name = stmt.get("target", {}).get("id", "")
    env_name = (prefix + name).upper()
    value = stmt.get("value")
    line = stmt.get("lineno", 0)
    required, default = False, None
    if value is None:
        required = True
    elif value.get("kind") == "const":
        default = None if value.get("value") is None else str(value.get("value"))
    elif _is_field_call(value):
        required, default = _field_call_required(value), _field_default(value)
        env_name = _resolve_field_alias(value, env_name)
    if env_name is None:
        return {"facts": [], "undecided": [make_undecided("pydantic_field_alias", base_boundary, rel_path, line, snippet, reason="field alias")]}
    boundary = _base_for(env_name, base_boundary, extra_external)
    return {"facts": [make_fact(env_name, boundary, "read", rel_path, line, snippet, required=required, default=default, source_rule="pydantic_base_settings")], "undecided": []}


def _extract_class(cls, rel_path, base_boundary, extra_external, text):
    if not _is_basesettings(cls):
        return {"facts": [], "undecided": []}
    prefix, has_nested = _extract_prefix(cls)
    line = cls.get("lineno", 0)
    undecided = [make_undecided("pydantic_nested_settings", base_boundary, rel_path, line, _snippet(text, line), reason="nested env delimiter")] if has_nested else []
    facts = []
    for stmt in cls.get("body", []):
        if all((stmt.get("kind") == "annassign", _is_field_target(stmt), not _starts_with_classvar(stmt))):
            r = _field_fact(stmt, prefix, _snippet(text, stmt.get("lineno", 0)), rel_path, base_boundary, extra_external)
            facts.extend(r.get("facts", []))
            undecided.extend(r.get("undecided", []))
    return {"facts": facts, "undecided": undecided}


def _collect(items, kind, text, rel_path, base_boundary, extra_external):
    facts = []
    undecided = []
    for it in items:
        if kind == "call":
            r = _extract_call(it, rel_path, base_boundary, extra_external)
        elif kind == "subscript":
            r = _extract_subscript(it, rel_path, base_boundary, extra_external)
        else:
            r = _extract_class(it, rel_path, base_boundary, extra_external, text)
        facts.extend(r.get("facts", []))
        undecided.extend(r.get("undecided", []))
    return {"facts": facts, "undecided": undecided}


def _validate_args(rel_path, text, base_boundary, extra_external):
    require(is_nonempty_str(rel_path), "rel_path must be non-empty str")
    require(isinstance(text, str), "text must be str")
    require(is_nonempty_str(base_boundary), "base_boundary must be non-empty str")
    _validate_extra_external(extra_external)
    return None


def scan_python(rel_path, text, base_boundary="app_runtime", extra_external=None):
    _validate_args(rel_path, text, base_boundary, extra_external)
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {"facts": [], "undecided": [make_undecided("python_syntax_error", base_boundary, rel_path, 1, "SyntaxError", reason="failed to parse Python AST")], "partial_parse": [{"path": rel_path.strip(), "reason": "python_syntax_error"}]}
    calls, subs, classes = _ast_extract_all(tree, text)
    r1 = _collect(calls, "call", text, rel_path, base_boundary, extra_external)
    r2 = _collect(subs, "subscript", text, rel_path, base_boundary, extra_external)
    r3 = _collect(classes, "class", text, rel_path, base_boundary, extra_external)
    facts = sorted(r1["facts"] + r2["facts"] + r3["facts"], key=lambda f: (f.get("line", 0), f.get("var", "")))
    undecided = sorted(r1["undecided"] + r2["undecided"] + r3["undecided"], key=lambda u: (u.get("line", 0), u.get("kind", "")))
    return {"facts": facts, "undecided": undecided, "partial_parse": []}
