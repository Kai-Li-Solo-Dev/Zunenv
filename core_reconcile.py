try:
    from model import (
        is_nonempty_str,
        is_dict_list,
        norm_fingerprint,
        make_verdict,
    )
except ModuleNotFoundError:
    import hashlib as _hl
    import re as _re

    _ENV_RE = _re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
    _VERDICTS = frozenset({
        "aligned", "missing_declaration", "unused_declaration",
        "default_conflict", "boundary_mismatch", "undecided",
    })

    def is_nonempty_str(value):
        return isinstance(value, str) and bool(value.strip())

    def is_dict_list(value):
        return isinstance(value, list) and all(isinstance(x, dict) for x in value)

    def norm_fingerprint(text):
        if not isinstance(text, str):
            raise ValueError("text must be str")
        return _hl.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()[:12]

    def make_verdict(var, boundary, verdict, evidence, rule_id, detail="", required=None, decision=None):
        if not (isinstance(var, str) and bool(_ENV_RE.match(var))):
            raise ValueError("invalid var")
        if not is_nonempty_str(boundary):
            raise ValueError("invalid boundary")
        if not is_nonempty_str(rule_id):
            raise ValueError("invalid rule_id")
        if not (isinstance(verdict, str) and verdict in _VERDICTS):
            raise ValueError("invalid verdict")
        if not isinstance(detail, str):
            raise ValueError("invalid detail")
        if required is not None and not isinstance(required, bool):
            raise ValueError("invalid required")
        if not is_dict_list(evidence):
            raise ValueError("invalid evidence")
        if decision is not None and not isinstance(decision, dict):
            raise ValueError("invalid decision")
        if verdict != "aligned" and len(evidence) == 0:
            raise ValueError("non-aligned verdict needs evidence")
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


def verdict_fingerprint(finding_id, evidence):
    if not is_nonempty_str(finding_id):
        raise ValueError("finding_id must be a non-empty str")
    if not is_dict_list(evidence):
        raise ValueError("evidence must be a list of dict")
    fps = [e["fingerprint"] for e in evidence if isinstance(e.get("fingerprint"), str)]
    if fps:
        fps.sort()
        return norm_fingerprint("|".join(fps))
    return norm_fingerprint(finding_id.strip())


def _attach_decision(v, d, cur_fp):
    state = "active" if d["fingerprint"] == cur_fp else "stale"
    return {
        "status": d["status"],
        "reason": d["reason"],
        "state": state,
        "target_boundary": d.get("target_boundary"),
    }


def apply_decisions(verdicts, decisions):
    if not is_dict_list(verdicts):
        raise ValueError("verdicts must be a list of dict")
    if not is_dict_list(decisions):
        raise ValueError("decisions must be a list of dict")
    index = {d["finding_id"]: d for d in decisions}
    out = []
    for v in verdicts:
        cur_fp = verdict_fingerprint(v["finding_id"], v["evidence"])
        new_v = dict(v)
        if v["finding_id"] in index:
            new_v["decision"] = _attach_decision(v, index[v["finding_id"]], cur_fp)
        else:
            new_v["decision"] = None
        out.append(new_v)
    return out


def _validate_reconcile_lists(facts, undecideds, coverage, decisions):
    if not is_dict_list(facts):
        raise ValueError("facts must be a list of dict")
    if not is_dict_list(undecideds):
        raise ValueError("undecideds must be a list of dict")
    if not isinstance(coverage, dict):
        raise ValueError("coverage must be a dict")
    if decisions is not None and not is_dict_list(decisions):
        raise ValueError("decisions must be None or a list of dict")


def _validate_reconcile_opts(mismatch_rules, reconcile_boundaries):
    if not isinstance(mismatch_rules, (dict, type(None))):
        raise ValueError("mismatch_rules must be None or a dict")
    if reconcile_boundaries is None:
        return None
    if not isinstance(reconcile_boundaries, list):
        raise ValueError("reconcile_boundaries must be None or a list of non-empty str")
    if not all(map(is_nonempty_str, reconcile_boundaries)):
        raise ValueError("reconcile_boundaries must be None or a list of non-empty str")


def _validate_reconcile_inputs(facts, undecideds, coverage, decisions, mismatch_rules, reconcile_boundaries):
    _validate_reconcile_lists(facts, undecideds, coverage, decisions)
    _validate_reconcile_opts(mismatch_rules, reconcile_boundaries)


def _has_repo_blind_spot(coverage):
    return bool(coverage.get("unsupported")) or bool(coverage.get("partial_parse")) or bool(coverage.get("unreadable"))


def _target_boundaries(facts, undecideds, reconcile_boundaries):
    if reconcile_boundaries is not None:
        return list(reconcile_boundaries)
    bs = {f["boundary"] for f in facts} | {u.get("boundary") for u in undecideds if u.get("boundary")}
    return sorted(bs)


def _case_both(var, boundary, reads, decls):
    r_defs = set(map(lambda r: r.get("default"), reads)) - {None}
    non_ov = list(filter(lambda d: not d.get("is_override"), decls))
    d_defs = set(map(lambda d: d.get("default"), non_ov)) - {None}
    if all((r_defs, d_defs, r_defs.isdisjoint(d_defs))):
        return make_verdict(var, boundary, "default_conflict", [reads[0], non_ov[0]], "core.default_conflict")
    if len(d_defs) > 1:
        return make_verdict(var, boundary, "default_conflict", non_ov[:2], "core.default_conflict")
    return make_verdict(var, boundary, "aligned", [reads[0], decls[0]], "core.aligned")


def _case_reads_only(var, boundary, reads, mode="service"):
    sorted_reads = sorted(reads, key=lambda r: (r["file"], r["line"]))
    if boundary == "os_builtin":
        return make_verdict(var, boundary, "aligned", sorted_reads, "core.os_builtin_implicit")
    reqs = set(map(lambda r: r.get("required"), reads))
    req = True if True in reqs else (False if reqs == {False} else None)
    if (mode in ("cli", "library"), req is False) == (True, True):
        return make_verdict(var, boundary, "aligned", sorted_reads, "core.optional_read_allowed", required=False)
    return make_verdict(var, boundary, "missing_declaration", sorted_reads, "core.missing_declaration", required=req)


def _case_decls_only(var, boundary, decls, undecideds, has_bu, has_repo_blind_spot):
    implicit_rules = {
        "os_builtin": "core.os_builtin_implicit",
        "third_party_service": "core.third_party_implicit",
    }
    if boundary in implicit_rules:
        return make_verdict(var, boundary, "aligned", decls, implicit_rules[boundary])
    if has_bu:
        ev = decls + list(filter(lambda u: u.get("boundary") == boundary, undecideds))
        verdict, rule_id, detail = "undecided", "core.shadowed_by_undecided", "dynamic or unresolved reader in boundary"
    elif has_repo_blind_spot:
        ev = decls
        verdict, rule_id, detail = "undecided", "core.repo_blind_spot", "unsupported, partial, or unreadable files in coverage"
    else:
        ev = decls
        verdict, rule_id, detail = "unused_declaration", "core.unused_declaration", ""
    return make_verdict(var, boundary, verdict, ev, rule_id, detail)


def _reconcile_one(boundary, var, facts, undecideds, has_repo_blind_spot, mode="service"):
    bf = list(filter(lambda f: f["boundary"] == boundary and f["var"] == var, facts))
    reads = list(filter(lambda f: f["role"] == "read", bf))
    decls = list(filter(lambda f: f["role"] in {"declare", "declare_commented"}, bf))
    if reads and decls:
        return _case_both(var, boundary, reads, decls)
    if reads:
        return _case_reads_only(var, boundary, reads, mode)
    matching = list(filter(lambda u: u.get("boundary") == boundary, undecideds))
    if decls:
        return _case_decls_only(var, boundary, decls, undecideds, bool(matching), has_repo_blind_spot)
    return make_verdict(var, boundary, "undecided", matching, "core.shadowed_by_undecided", detail="dynamic or unresolved reader in boundary")


def _build_runtime_mismatches(facts, build_boundaries, runtime_boundaries):
    b_set, r_set, decl_roles = set(build_boundaries), set(runtime_boundaries), {"declare", "declare_commented"}
    b_decls, r_decls, r_reads = {}, set(), {}
    for f in facts:
        b, v, r = f["boundary"], f["var"], f["role"]
        if (b in b_set, r in decl_roles) == (True, True):
            b_decls.setdefault(v, f)
        if (b in r_set, r in decl_roles) == (True, True):
            r_decls.add((b, v))
        if (b in r_set, r) == (True, "read"):
            r_reads.setdefault((b, v), f)
    keys = sorted(filter(lambda k: k[1] in b_decls, set(r_reads) - r_decls))
    return [make_verdict(v, rb, "boundary_mismatch", [b_decls[v], r_reads[(rb, v)]], "core.build_only_read_at_runtime", "declared in build boundary but only read at runtime") for rb, v in keys]


def _public_secret_mismatches(facts, public_boundaries, secret_substrings):
    seen = set()
    out = []
    for f in facts:
        if f["boundary"] not in public_boundaries:
            continue
        key = (f["boundary"], f["var"])
        if key in seen:
            continue
        if any(sub in f["var"] for sub in secret_substrings):
            seen.add(key)
            out.append(make_verdict(f["var"], f["boundary"], "boundary_mismatch", [f], "core.secret_in_public_boundary", detail="secret substring in public boundary"))
    return out


def _cross_boundary_mismatches(facts, mismatch_rules):
    if mismatch_rules is None:
        return []
    b = mismatch_rules.get("build_boundaries")
    r = mismatch_rules.get("runtime_boundaries")
    p = mismatch_rules.get("public_boundaries")
    s = mismatch_rules.get("secret_substrings")
    a = _build_runtime_mismatches(facts, b, r) if (b and r) else []
    c = _public_secret_mismatches(facts, p, s) if (p and s) else []
    return a + c


def reconcile(facts, undecideds, coverage, decisions, mismatch_rules, reconcile_boundaries, mode):
    _validate_reconcile_inputs(facts, undecideds, coverage, decisions, mismatch_rules, reconcile_boundaries)
    if mode not in ("service", "cli", "library"):
        raise ValueError("invalid mode")
    blind = _has_repo_blind_spot(coverage)
    b_set = set(_target_boundaries(facts, undecideds, reconcile_boundaries))
    out = _cross_boundary_mismatches(facts, mismatch_rules)
    ev_items = sum(map(lambda v: v["evidence"], out), [])
    done = set(map(lambda v: (v["boundary"], v["var"]), out)) | set(map(lambda e: (e.get("boundary"), e.get("var")), ev_items))
    active = filter(lambda f: f["boundary"] in b_set and f["role"] != "write", facts)
    pairs = sorted(set(map(lambda f: (f["boundary"], f["var"]), active)) - done)
    out.extend(map(lambda bv: _reconcile_one(bv[0], bv[1], facts, undecideds, blind, mode), pairs))
    out.sort(key=lambda v: (v["boundary"], v["var"]))
    return apply_decisions(out, decisions) if decisions is not None else out


def compute_exit_code(verdicts, coverage):
    if (is_dict_list(verdicts), isinstance(coverage, dict)) != (True, True):
        raise ValueError("invalid inputs")
    if any((coverage.get("unreadable_count", 0) != 0, coverage.get("undecided_count", 0) != 0, coverage.get("unsupported_count", 0) != 0, coverage.get("partial_parse_count", 0) != 0)):
        return 1
    for v in verdicts:
        d = v.get("decision")
        active = isinstance(d, dict) and d.get("state") == "active"
        if (v.get("verdict") == "aligned", active) == (False, False):
            return 1
    return 0


def diff_inventories(baseline_vars, current_vars):
    for m in (baseline_vars, current_vars):
        if not isinstance(m, dict):
            raise ValueError("invalid inventory")
        if not all(map(lambda kv: (isinstance(kv[0], str), isinstance(kv[1], list)) == (True, True), m.items())):
            raise ValueError("invalid inventory")
        if not all(map(lambda x: isinstance(x, str), sum(m.values(), []))):
            raise ValueError("invalid inventory")
    to_pairs = lambda m: set(sum(map(lambda kv: list(zip([kv[0]] * len(kv[1]), kv[1])), m.items()), []))
    base_p, cur_p = to_pairs(baseline_vars), to_pairs(current_vars)
    fmt = lambda ps: list(map(lambda bv: {"boundary": bv[0], "var": bv[1]}, sorted(ps)))
    return {"added": fmt(cur_p - base_p), "removed": fmt(base_p - cur_p), "unchanged_count": len(base_p & cur_p)}
