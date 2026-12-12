import re

try:
    from model import (
        is_nonempty_str,
        is_valid_env_name,
        split_inline_comment,
        extract_substitution_vars,
        make_fact,
        make_undecided,
    )
    from rules_default import (
        _validate_extra_external,
        _validate_service_owners,
        is_builtin_var,
        is_frontend_var,
        is_test_path,
        is_override_config_path,
        classify_compose_service,
    )
except ModuleNotFoundError:
    import hashlib
    import re

    ROLES = frozenset({"read", "write", "declare", "declare_commented"})
    VERDICTS = frozenset({
        "aligned",
        "missing_declaration",
        "unused_declaration",
        "default_conflict",
        "boundary_mismatch",
        "undecided",
    })
    DECISION_STATUSES = frozenset({
        "accepted",
        "external",
        "ignored_optional",
        "assigned_boundary",
    })

    ENV_NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
    NAME_PREFIX_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
    FINGERPRINT_RE = re.compile(r"[0-9a-f]{12}")


    def require(cond, message):
        if not cond:
            raise ValueError(message)
        return None


    def is_nonempty_str(value):
        return isinstance(value, str) and value.strip() != ""


    def is_line_number(value):
        return isinstance(value, int) and not isinstance(value, bool) and value >= 1


    def is_optional_bool(value):
        return value is None or isinstance(value, bool)


    def is_optional_str(value):
        return value is None or isinstance(value, str)


    def is_optional_nonempty_str(value):
        return value is None or is_nonempty_str(value)


    def is_dict_list(value):
        return isinstance(value, list) and all(isinstance(item, dict) for item in value)


    def is_str_map(value):
        return isinstance(value, dict) and all(is_nonempty_str(k) and is_nonempty_str(v) for k, v in value.items())


    def normalize_str_list(values, field):
        require(isinstance(values, list) and all(is_nonempty_str(v) for v in values), f"invalid {field}")
        return sorted(set(values))


    def check_records(records, keys, field):
        require(isinstance(records, list), f"invalid {field}")
        for record in records:
            require(
                isinstance(record, dict) and all(is_nonempty_str(record.get(k)) for k in keys),
                f"invalid {field}",
            )
        return list(records)


    def is_valid_env_name(name):
        return isinstance(name, str) and ENV_NAME_RE.fullmatch(name) is not None


    def is_valid_fingerprint(value):
        return isinstance(value, str) and FINGERPRINT_RE.fullmatch(value) is not None


    def norm_fingerprint(text):
        require(isinstance(text, str), "text must be str")
        collapsed = " ".join(text.split())
        return hashlib.sha256(collapsed.encode("utf-8")).hexdigest()[:12]


    def count_preceding_backslashes(text, idx):
        n = 0
        j = idx - 1
        while j >= 0 and text[j] == "\\":
            n += 1
            j -= 1
        return n


    def find_closing_quote(value, quote, start):
        for j in range(start, len(value)):
            if value[j] == quote and count_preceding_backslashes(value, j) % 2 == 0:
                return j
        return -1


    def comment_scan_start(value):
        open_idx = len(value) - len(value.lstrip())
        if open_idx < len(value) and value[open_idx] in "'\"":
            close = find_closing_quote(value, value[open_idx], open_idx + 1)
            if close == -1:
                return -1
            return close + 1
        return 0


    def split_inline_comment(value):
        require(isinstance(value, str), "value must be str")
        start = comment_scan_start(value)
        if start == -1:
            return (value, None)
        for idx in range(max(start, 1), len(value)):
            if value[idx] == "#" and value[idx - 1].isspace() and count_preceding_backslashes(value, idx) % 2 == 0:
                return (value[:idx].rstrip(), value[idx:])
        return (value, None)


    def find_matching_brace(text, open_idx):
        depth = 0
        for j in range(open_idx, len(text)):
            if text[j] == "{":
                depth += 1
            elif text[j] == "}":
                depth -= 1
                if depth == 0:
                    return j
        return -1


    def read_substitution_at(text, i):
        if text[i + 1:i + 2] == "{":
            if find_matching_brace(text, i + 1) == -1:
                return ("", i + 2)
            m = NAME_PREFIX_RE.match(text, i + 2)
            name = m.group(0) if m else ""
            return (name, i + 2 + len(name))
        m = NAME_PREFIX_RE.match(text, i + 1)
        name = m.group(0) if m else ""
        return (name, i + 1 + len(name))


    def collect_vars(text):
        names = []
        i = 0
        while i < len(text):
            if text[i] != "$" or count_preceding_backslashes(text, i) % 2 == 1:
                i += 1
                continue
            name, i = read_substitution_at(text, i)
            if name:
                names.append(name)
        return names


    def extract_substitution_vars(value):
        require(isinstance(value, str), "value must be str")
        s = value.strip()
        if len(s) >= 2 and s[0] == "'" and s[-1] == "'":
            return []
        names = collect_vars(s)
        return list(dict.fromkeys(n for n in names if is_valid_env_name(n)))


    def validate_fact_fields(var, boundary, role, file, line, snippet, required, default, service, is_override, source_rule):
        require(is_valid_env_name(var), "invalid var")
        require(is_nonempty_str(boundary), "invalid boundary")
        require(isinstance(role, str) and role in ROLES, "invalid role")
        require(is_nonempty_str(file), "invalid file")
        require(is_line_number(line), "invalid line")
        require(isinstance(snippet, str), "invalid snippet")
        require(isinstance(source_rule, str), "invalid source_rule")
        require(is_optional_bool(required), "invalid required")
        require(is_optional_str(default), "invalid default")
        require(is_optional_nonempty_str(service), "invalid service")
        require(isinstance(is_override, bool), "invalid is_override")
        require(not (role == "write" and required is not None), "write fact cannot set required")
        return None


    def make_fact(var, boundary, role, file, line, snippet, required=None, default=None, service=None, is_override=False, source_rule=""):
        validate_fact_fields(var, boundary, role, file, line, snippet, required, default, service, is_override, source_rule)
        return {
            "var": var,
            "boundary": boundary.strip(),
            "role": role,
            "file": file.strip(),
            "line": line,
            "snippet": snippet,
            "fingerprint": norm_fingerprint(snippet),
            "required": required,
            "default": default,
            "service": service,
            "is_override": is_override,
            "source_rule": source_rule,
        }


    def make_undecided(kind, boundary, file, line, snippet, reason=""):
        require(is_nonempty_str(kind), "invalid kind")
        require(is_nonempty_str(boundary), "invalid boundary")
        require(is_nonempty_str(file), "invalid file")
        require(is_line_number(line), "invalid line")
        require(isinstance(snippet, str), "invalid snippet")
        require(isinstance(reason, str), "invalid reason")
        return {
            "kind": kind.strip(),
            "boundary": boundary.strip(),
            "file": file.strip(),
            "line": line,
            "snippet": snippet,
            "fingerprint": norm_fingerprint(snippet),
            "reason": reason,
        }


    def validate_verdict_fields(var, boundary, verdict, evidence, rule_id, detail, required, decision):
        require(is_valid_env_name(var), "invalid var")
        require(is_nonempty_str(boundary), "invalid boundary")
        require(is_nonempty_str(rule_id), "invalid rule_id")
        require(isinstance(verdict, str) and verdict in VERDICTS, "invalid verdict")
        require(isinstance(detail, str), "invalid detail")
        require(is_optional_bool(required), "invalid required")
        require(is_dict_list(evidence), "invalid evidence")
        require(decision is None or isinstance(decision, dict), "invalid decision")
        require(verdict == "aligned" or len(evidence) > 0, "non-aligned verdict needs evidence")
        return None


    def make_verdict(var, boundary, verdict, evidence, rule_id, detail="", required=None, decision=None):
        validate_verdict_fields(var, boundary, verdict, evidence, rule_id, detail, required, decision)
        b = boundary.strip()
        return {
            "finding_id": f"{b}::{var}",
            "var": var,
            "boundary": b,
            "verdict": verdict,
            "evidence": list(evidence),
            "rule_id": rule_id.strip(),
            "detail": detail,
            "required": required,
            "decision": decision,
        }


    def make_decision(finding_id, fingerprint, status, reason, target_boundary=None):
        require(is_nonempty_str(finding_id), "invalid finding_id")
        require(is_nonempty_str(reason), "invalid reason")
        require(is_valid_fingerprint(fingerprint), "invalid fingerprint")
        require(isinstance(status, str) and status in DECISION_STATUSES, "invalid status")
        if status == "assigned_boundary":
            require(is_nonempty_str(target_boundary), "assigned_boundary needs target_boundary")
            tb = target_boundary.strip()
        else:
            require(target_boundary is None, "target_boundary must be None")
            tb = None
        return {
            "finding_id": finding_id.strip(),
            "fingerprint": fingerprint,
            "status": status,
            "reason": reason.strip(),
            "target_boundary": tb,
        }


    def make_coverage(scanned, excluded, unsupported, partial_parse, unreadable, undecided_count=0):
        s = normalize_str_list(scanned, "scanned")
        ex = check_records(excluded, ("path", "rule"), "excluded")
        un = check_records(unsupported, ("path", "rule"), "unsupported")
        pp = check_records(partial_parse, ("path", "reason"), "partial_parse")
        ur = check_records(unreadable, ("path", "error"), "unreadable")
        require(isinstance(undecided_count, int) and not isinstance(undecided_count, bool) and undecided_count >= 0, "invalid undecided_count")
        return {
            "scanned_count": len(s),
            "excluded_count": len(ex),
            "unsupported_count": len(un),
            "partial_parse_count": len(pp),
            "unreadable_count": len(ur),
            "undecided_count": undecided_count,
            "scanned": s,
            "excluded": ex,
            "unsupported": un,
            "partial_parse": pp,
            "unreadable": ur,
        }


    def make_provenance(tool_version, rule_sets, readers):
        require(is_nonempty_str(tool_version), "invalid tool_version")
        require(is_str_map(rule_sets), "invalid rule_sets")
        r = normalize_str_list(readers, "readers")
        return {
            "tool_version": tool_version.strip(),
            "rule_sets": dict(sorted(rule_sets.items())),
            "readers": r,
        }

    import re

    try:
        from model import is_nonempty_str
    except ModuleNotFoundError:
        def is_nonempty_str(value):
            return isinstance(value, str) and bool(value.strip())

    RULE_SET_NAME = "default"
    RULE_SET_VERSION = "default-v1"

    DEFAULT_BOUNDARIES = (
        "app_runtime",
        "frontend_build",
        "container_build",
        "third_party_service",
        "ci",
        "test",
        "os_builtin",
    )

    FRONTEND_PREFIXES = ("VITE_", "NEXT_PUBLIC_", "REACT_APP_", "PUBLIC_")

    BUILTIN_PREFIXES = (
        "GITHUB_",
        "ACTIONS_",
        "RUNNER_",
        "NPM_",
        "NPM_CONFIG_",
        "CARGO_",
        "PYTEST_",
        "NEXT_RUNTIME",
        "UV_",
        "PIP_",
        "POETRY_",
        "PNPM_",
        "YARN_",
    )

    BUILTIN_EXACT = frozenset({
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

    KNOWN_INFRA_IMAGES = frozenset({
        "postgres", "postgresql", "postgis", "mysql", "mariadb", "redis", "valkey",
        "clickhouse", "clickhouse-server", "mongo", "mongodb", "nginx", "caddy",
        "traefik", "haproxy", "adminer", "pgadmin", "pgadmin4", "mailcatcher",
        "mailpit", "mailhog", "minio", "rabbitmq", "kafka", "zookeeper",
        "elasticsearch", "opensearch", "grafana", "prometheus", "memcached",
        "nats", "localstack", "alpine", "busybox", "ubuntu", "debian",
    })

    TEST_SERVICE_TOKENS = ("test", "playwright", "e2e", "cypress")
    TEST_SERVICE_PATTERN = re.compile("|".join(TEST_SERVICE_TOKENS))

    SECRET_SUBSTRINGS = ("SECRET", "PASSWORD", "PRIVATE_KEY", "API_KEY", "TOKEN", "PASSWD")

    TEST_DIR_SEGMENTS = frozenset({"tests", "test", "__tests__", "spec", "specs", "fixtures", "e2e"})
    TEST_BASENAME_SUFFIXES = ("_test.py", ".test.ts", ".test.js", ".spec.ts", ".spec.js")
    OVERRIDE_SUFFIXES = (".override.yml", ".override.yaml", ".dev.yml", ".dev.yaml")
    SHELL_SUFFIXES = (".sh", ".bash", ".zsh")
    TERRAFORM_SUFFIXES = (".tf", ".tfvars")
    YAML_SUFFIXES = (".yml", ".yaml")
    K8S_DIR_SEGMENTS = frozenset({"k8s", "kubernetes", "helm", "charts"})


    def _validate_extra_external(extra_external):
        if extra_external is None:
            return None
        if not isinstance(extra_external, list):
            raise ValueError("extra_external must be None or list[str]")
        for x in extra_external:
            if not isinstance(x, str):
                raise ValueError("extra_external must be None or list[str]")
        return None


    def is_builtin_var(name, extra_external=None):
        if not isinstance(name, str):
            raise ValueError("name must be a str")
        _validate_extra_external(extra_external)
        if name in BUILTIN_EXACT:
            return True
        if name.startswith(BUILTIN_PREFIXES):
            return True
        return extra_external is not None and name in extra_external


    def is_frontend_var(name):
        if not isinstance(name, str):
            raise ValueError("name must be a str")
        return name.startswith(FRONTEND_PREFIXES)


    def is_test_path(rel_path):
        if not isinstance(rel_path, str):
            raise ValueError("rel_path must be a str")
        parts = rel_path.replace("\\", "/").split("/")
        base = parts[-1].lower()
        return any((
            bool(TEST_DIR_SEGMENTS.intersection(parts[:-1])),
            base.startswith(("test_", "test-")),
            base.endswith(TEST_BASENAME_SUFFIXES),
            "playwright" in base,
            ".test." in base,
        ))


    def is_override_config_path(rel_path):
        if not isinstance(rel_path, str):
            raise ValueError("rel_path must be a str")
        base = rel_path.replace("\\", "/").rsplit("/", 1)[-1].lower()
        if base == ".env.local":
            return True
        if base.endswith(OVERRIDE_SUFFIXES):
            return True
        return base.startswith(".env.") and base.endswith(".local")


    def classify_unsupported_file(rel_path):
        if not isinstance(rel_path, str):
            raise ValueError("rel_path must be a str")
        parts = rel_path.replace("\\", "/").lower().split("/")
        base = parts[-1]
        k8s_hit = base.endswith(YAML_SUFFIXES) and bool(K8S_DIR_SEGMENTS.intersection(parts[:-1]))
        rules = (
            (base.endswith(SHELL_SUFFIXES), "unsupported_shell"),
            (base.endswith(".go"), "unsupported_go"),
            (base.endswith(TERRAFORM_SUFFIXES), "unsupported_terraform"),
            (k8s_hit, "unsupported_k8s_helm"),
        )
        for hit, kind in rules:
            if hit:
                return kind
        return None


    def _validate_compose_scalars(service_name, has_build, image, repo_name):
        checks = (
            (not is_nonempty_str(service_name), "service_name must be a non-empty str"),
            (not is_nonempty_str(repo_name), "repo_name must be a non-empty str"),
            (not isinstance(has_build, bool), "has_build must be a bool"),
            (not isinstance(image, (str, type(None))), "image must be None or str"),
        )
        for bad, msg in checks:
            if bad:
                raise ValueError(msg)
        return None


    def _validate_service_owners(service_owners):
        if service_owners is None:
            return None
        if not isinstance(service_owners, dict):
            raise ValueError("service_owners must be None or dict[str, str]")
        for k, v in service_owners.items():
            if not isinstance(k, str) or not isinstance(v, str):
                raise ValueError("service_owners must be None or dict[str, str]")
        return None


    def _image_parts(image):
        s = image.strip().strip('"').strip("'")
        s = s.split("@", 1)[0]
        segments = s.split("/")
        last = segments[-1].split(":", 1)[0]
        img = "/".join(segments[:-1] + [last]).lower()
        return (img, last.lower())


    def _is_known_infra(img, last_seg):
        if last_seg in KNOWN_INFRA_IMAGES:
            return True
        return any(seg in KNOWN_INFRA_IMAGES for seg in img.split("/"))


    def _classify_compose_image(image, repo_name):
        img, last_seg = _image_parts(image)
        if _is_known_infra(img, last_seg):
            return {"boundary": "third_party_service", "rule_id": "default.known_infra_image", "undecided": False}
        if "${" in image:
            return {"boundary": "app_runtime", "rule_id": "default.compose_image_template", "undecided": False}
        rn = repo_name.strip().lower().replace("_", "-")
        if rn in img or last_seg == rn:
            return {"boundary": "app_runtime", "rule_id": "default.compose_self_image", "undecided": False}
        return {"boundary": None, "rule_id": "default.unknown_service_owner", "undecided": True}


    def classify_compose_service(service_name, has_build, image, repo_name, service_owners=None):
        _validate_compose_scalars(service_name, has_build, image, repo_name)
        _validate_service_owners(service_owners)
        owners = service_owners or {}
        if service_name in owners:
            return {"boundary": owners[service_name], "rule_id": "config.service_owner_override", "undecided": False}
        if TEST_SERVICE_PATTERN.search(service_name.lower()):
            return {"boundary": "test", "rule_id": "default.test_service", "undecided": False}
        if has_build:
            return {"boundary": "app_runtime", "rule_id": "default.compose_build", "undecided": False}
        if image:
            return _classify_compose_image(image, repo_name)
        return {"boundary": "app_runtime", "rule_id": "default.compose_default_app", "undecided": False}


    def default_mismatch_rules():
        return {
            "build_boundaries": ["container_build"],
            "runtime_boundaries": ["app_runtime"],
            "public_boundaries": ["frontend_build"],
            "secret_substrings": list(SECRET_SUBSTRINGS),
        }


def _dockerfile_run_reads(text):
    arg_vars = set(re.findall(r"(?m)^\s*ARG\s+([A-Z][A-Z0-9_]*)", text))
    if not arg_vars:
        return []
    out = []
    ref_pat = re.compile(r"\$\{?([A-Z][A-Z0-9_]*)\}?")
    for idx, line in enumerate(text.split("\n"), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if re.match(r"^(?:ENV|ARG)\s+", stripped):
            continue
        for var in ref_pat.findall(stripped):
            if var in arg_vars:
                out.append((idx, var, stripped))
    return out


def _ci_env_entries(text):
    out = []
    env_indent = None
    kv_pat = re.compile(r"^([A-Z][A-Z0-9_]*)\s*:")
    for idx, line in enumerate(text.split("\n"), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        if env_indent is not None and indent <= env_indent:
            env_indent = None
        if re.match(r"^(?:-\s+)?env\s*:\s*$", stripped):
            env_indent = indent
            continue
        if env_indent is not None:
            m = kv_pat.match(stripped)
            if m:
                out.append((idx, m.group(1), stripped))
    return out


def _validate_reader_args(rel_path, text, extra_external):
    if not is_nonempty_str(rel_path):
        raise ValueError("rel_path must be non-empty str")
    if not isinstance(text, str):
        raise ValueError("text must be str")
    _validate_extra_external(extra_external)


def _strip_quotes(s):
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        return s[1:-1]
    return s


def _env_value(raw_val):
    val, _comment = split_inline_comment(raw_val)
    val = _strip_quotes(val.strip())
    if not val or val.startswith("#") or "${" in val:
        return None
    return val


def _env_boundary(var, extra_external):
    if is_builtin_var(var, extra_external):
        return "os_builtin"
    if is_frontend_var(var):
        return "frontend_build"
    return "app_runtime"


def _dockerfile_boundary(var, kw, extra_external):
    if is_builtin_var(var, extra_external):
        return "os_builtin"
    if is_frontend_var(var):
        return "frontend_build"
    if kw == "ARG":
        return "container_build"
    return "app_runtime"


def _has_yaml_unsupported(text):
    for line in text.split("\n"):
        s = line.split("#", 1)[0]
        if re.search(r"(?:^|\s)&[A-Za-z_]\w*", s):
            return True
        if re.search(r"(?:^|\s)\*[A-Za-z_]\w*", s):
            return True
        if re.search(r"(?:^|\s)<<:", s):
            return True
    return False


def _parse_env_line(stripped):
    s = stripped
    had_dash = s.startswith("- ")
    if had_dash:
        s = s[2:].strip()
    if "=" in s:
        k, v = s.split("=", 1)
        return (k.strip(), v.strip())
    if ":" in s:
        k, v = s.split(":", 1)
        return (k.strip(), v.strip())
    if had_dash and is_valid_env_name(s):
        return (s, "")
    return (None, None)


def _start_service(state, services, idx, stripped, indent):
    name = stripped.split(":", 1)[0].strip()
    current = {"name": name, "line": idx, "has_build": False, "image": None, "env_lines": []}
    services.append(current)
    state["current"] = current
    state["current_indent"] = indent
    state["in_env"] = False
    state["env_indent"] = -1
    return {"state": state, "services": services}


def _service_field(current, stripped, indent, state):
    if stripped.startswith("build:"):
        current["has_build"] = True
    elif stripped.startswith("image:"):
        val = stripped[len("image:"):].strip()
        current["image"] = val if val else None
    elif stripped.startswith("environment:"):
        state["in_env"] = True
        state["env_indent"] = indent
    return {"current": current, "state": state}


def _compose_step(state, services, idx, stripped, indent):
    if stripped.startswith("services:"):
        state.update({"in_services": True, "services_indent": indent})
        return
    if any((not state["in_services"], indent <= state["services_indent"])):
        state.update({"in_services": False, "current": None})
        return
    if any((state["current"] is None, indent <= state["current_indent"])):
        _start_service(state, services, idx, stripped, indent)
        return
    if all((state["in_env"], indent > state["env_indent"])):
        state["current"]["env_lines"].append((idx, stripped))
        return
    state["in_env"] = False
    _service_field(state["current"], stripped, indent, state)


def _parse_compose_services(text):
    services = []
    state = {"in_services": False, "services_indent": -1, "current": None, "current_indent": -1, "in_env": False, "env_indent": -1}
    for idx, line in enumerate(text.split("\n"), 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        _compose_step(state, services, idx, stripped, indent)
    return services


def _compose_service_facts(svc, rel_path, repo_name, service_owners, is_override, is_test, facts, undecided, third_party):
    if is_test:
        cls = {"boundary": "test", "undecided": False}
    else:
        cls = classify_compose_service(svc["name"], svc["has_build"], svc["image"], repo_name, service_owners)
    boundary = cls["boundary"]
    if cls["undecided"]:
        undecided.append(make_undecided("unknown_service_owner", "app_runtime", rel_path, svc["line"], f"service '{svc['name']}' image: {svc['image']}", reason="unknown compose service owner"))
        return
    tp_texts = [str(svc.get("image", ""))]
    for idx, raw in svc["env_lines"]:
        key, val = _parse_env_line(raw)
        if is_valid_env_name(key):
            val_str = str(val)
            facts.append(make_fact(key, boundary, "declare", rel_path, idx, raw, default=_env_value(val_str), service=svc["name"], is_override=is_override, source_rule="compose"))
            tp_texts.append(val_str)
    if boundary == "third_party_service":
        third_party.extend(extract_substitution_vars(" ".join(tp_texts)))


def scan_env_file(rel_path, text, extra_external=None):
    _validate_reader_args(rel_path, text, extra_external)
    is_override = is_override_config_path(rel_path)
    facts = []
    active_re = re.compile(r"^(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=(.*)$")
    commented_re = re.compile(r"^#\s*([A-Z][A-Z0-9_]{2,})\s*=(.*)$")
    for idx, line in enumerate(text.split("\n"), 1):
        stripped = line.strip()
        if not stripped:
            continue
        m = active_re.match(stripped)
        if m:
            var, raw_val = m.group(1), m.group(2)
            default = _env_value(raw_val)
            boundary = _env_boundary(var, extra_external)
            facts.append(make_fact(var, boundary, "declare", rel_path, idx, stripped, default=default, is_override=is_override, source_rule="env_file"))
            continue
        m = commented_re.match(stripped)
        if m:
            var, raw_val = m.group(1), m.group(2)
            default = _env_value(raw_val)
            boundary = _env_boundary(var, extra_external)
            facts.append(make_fact(var, boundary, "declare_commented", rel_path, idx, stripped, default=default, is_override=is_override, source_rule="env_commented"))
    return {"facts": facts, "undecided": [], "partial_parse": []}


def scan_dockerfile(rel_path, text, extra_external=None):
    _validate_reader_args(rel_path, text, extra_external)
    pat = re.compile(r"^(ENV|ARG)\s+([A-Z][A-Z0-9_]*)(?:[=\s]+(.*))?$")
    facts = []
    for idx, line in enumerate(text.split("\n"), 1):
        stripped = line.strip()
        m = pat.match(stripped)
        if m:
            kw, var = m.group(1), m.group(2)
            val = _strip_quotes((m.group(3) or "").strip())
            default = None if any((not val, "$" in val)) else val
            facts.append(make_fact(var, _dockerfile_boundary(var, kw, extra_external), "declare", rel_path, idx, stripped, default=default, source_rule=f"dockerfile_{kw}"))
    for idx, var, stripped in _dockerfile_run_reads(text):
        facts.append(make_fact(var, _dockerfile_boundary(var, "ARG", extra_external), "read", rel_path, idx, stripped, required=False, source_rule="dockerfile_RUN"))
    return {"facts": facts, "undecided": [], "partial_parse": []}


def scan_compose(rel_path, text, repo_name, service_owners=None, extra_external=None):
    _validate_reader_args(rel_path, text, extra_external)
    if not is_nonempty_str(repo_name):
        raise ValueError("repo_name must be non-empty str")
    _validate_service_owners(service_owners)
    partial_parse = [{"path": rel_path.strip(), "reason": "yaml_anchors_or_merge_keys"}] if _has_yaml_unsupported(text) else []
    is_override, is_test = is_override_config_path(rel_path), is_test_path(rel_path)
    facts, undecided, third_party = [], [], []
    for svc in _parse_compose_services(text):
        _compose_service_facts(svc, rel_path, repo_name, service_owners, is_override, is_test, facts, undecided, third_party)
    return {"facts": facts, "undecided": undecided, "partial_parse": partial_parse, "third_party_consumed": sorted(set(third_party))}


def scan_ci(rel_path, text, extra_external=None):
    _validate_reader_args(rel_path, text, extra_external)
    facts = []
    pat = re.compile(r"\$\{\{\s*(?:secrets|vars|env)\.([A-Z][A-Z0-9_]*)\s*\}\}")
    for idx, line in enumerate(text.split("\n"), 1):
        stripped = line.strip()
        for m in pat.finditer(stripped):
            var = m.group(1)
            boundary = "os_builtin" if is_builtin_var(var, extra_external) else "ci"
            facts.append(make_fact(var, boundary, "declare", rel_path, idx, stripped, source_rule="ci"))
            facts.append(make_fact(var, boundary, "read", rel_path, idx, stripped, required=False, source_rule="ci"))
    for idx, var, stripped in _ci_env_entries(text):
        boundary = "os_builtin" if is_builtin_var(var, extra_external) else "ci"
        facts.append(make_fact(var, boundary, "declare", rel_path, idx, stripped, source_rule="ci_env"))
        facts.append(make_fact(var, boundary, "read", rel_path, idx, stripped, required=False, source_rule="ci_env"))
    return {"facts": facts, "undecided": [], "partial_parse": []}
