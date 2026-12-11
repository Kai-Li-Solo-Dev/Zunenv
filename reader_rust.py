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


def _validate_scan_rust_args(rel_path, text, base_boundary, extra_external):
    if not (isinstance(rel_path, str) and rel_path.strip()):
        raise ValueError("rel_path must be a non-empty string")
    if not isinstance(text, str):
        raise ValueError("text must be a str")
    if not (isinstance(base_boundary, str) and base_boundary.strip()):
        raise ValueError("base_boundary must be a non-empty string")
    _validate_extra_external(extra_external)
    return None


def _rust_runtime_fact(rel_path, line_no, stripped, base_boundary, extra_external):
    m = re.search(r'(?:std::env::|env::)(var|var_os)\(\s*"([^"]+)"\s*\)', stripped)
    if m is None:
        return None
    var = m.group(2)
    if not is_valid_env_name(var):
        return None
    boundary = "os_builtin" if is_builtin_var(var, extra_external) else base_boundary
    required = (".unwrap()" in stripped) or (".expect(" in stripped)
    return make_fact(var, boundary, "read", rel_path, line_no, stripped, required=required, source_rule="rust_env")


def _rust_macro_fact(rel_path, line_no, stripped, base_boundary, extra_external):
    m = re.search(r'(option_env|env)!\(\s*"([^"]+)"\s*\)', stripped)
    if m is None:
        return None
    macro = m.group(1)
    var = m.group(2)
    if not is_valid_env_name(var):
        return None
    if is_builtin_var(var, extra_external):
        boundary = "os_builtin"
    elif macro == "option_env":
        boundary = "container_build"
    else:
        boundary = base_boundary
    required = (macro == "env")
    return make_fact(var, boundary, "read", rel_path, line_no, stripped, required=required, source_rule=f"{macro}!")


def _rust_dynamic_undecided(rel_path, line_no, stripped, base_boundary):
    m = re.search(r'(?:std::env::|env::)(?:var|var_os)\(\s*([^"\)\s][^\)]*)\)', stripped)
    if m is None:
        return None
    return make_undecided("dynamic_rust_env", base_boundary, rel_path, line_no, stripped, reason="non-literal env var name")


def _scan_rust_line(rel_path, line_no, raw, base_boundary, extra_external):
    stripped = raw.strip()
    if not stripped or stripped.startswith("//"):
        return [[], []]
    fact = _rust_runtime_fact(rel_path, line_no, stripped, base_boundary, extra_external)
    ufact = _rust_macro_fact(rel_path, line_no, stripped, base_boundary, extra_external)
    und = _rust_dynamic_undecided(rel_path, line_no, stripped, base_boundary)
    facts_out = []
    if fact is not None:
        facts_out.append(fact)
    if ufact is not None:
        facts_out.append(ufact)
    unds_out = []
    if und is not None:
        unds_out.append(und)
    return [facts_out, unds_out]


def scan_rust(rel_path, text, base_boundary="app_runtime", extra_external=None):
    _validate_scan_rust_args(rel_path, text, base_boundary, extra_external)
    facts = []
    undecided = []
    for idx, raw in enumerate(text.splitlines(), start=1):
        fs, us = _scan_rust_line(rel_path, idx, raw, base_boundary, extra_external)
        facts.extend(fs)
        undecided.extend(us)
    facts.sort(key=lambda d: (d["line"], d["var"]))
    undecided.sort(key=lambda d: (d["line"], d["kind"]))
    return {"facts": facts, "undecided": undecided, "partial_parse": []}
