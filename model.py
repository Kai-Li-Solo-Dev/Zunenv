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
