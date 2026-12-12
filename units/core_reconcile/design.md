# core_reconcile Design

## Overview
Pure fixed-core reconciliation engine. Zero I/O. Depends only on `model` helpers and Python stdlib.

All detail strings used in `make_verdict` calls are fixed constants (documented below) so tests can assert exact equality.

### Fixed detail strings
- `DETAIL_SHADOWED = "dynamic or unresolved reader in boundary"`
- `DETAIL_REPO_BLIND = "unsupported, partial, or unreadable files in coverage"`
- `DETAIL_BUILD_ONLY = "declared in build boundary but only read at runtime"`
- `DETAIL_SECRET_PUBLIC = "secret substring in public boundary"`

---

### verdict_fingerprint
- 拿到：`finding_id: str`, `evidence: list[dict]`
- 交出：`str` (12-char lowercase hex fingerprint)
- 要做的事：
  - If `not is_nonempty_str(finding_id)` → raise `ValueError("finding_id must be a non-empty str")`.
  - If `not is_dict_list(evidence)` → raise `ValueError("evidence must be a list of dict")`.
  - Build `fps = [e["fingerprint"] for e in evidence if isinstance(e.get("fingerprint"), str)]`.
  - If `fps` is non-empty: `fps.sort()`; return `norm_fingerprint("|".join(fps))`.
  - Otherwise return `norm_fingerprint(finding_id.strip())`.
- 例子：
  - `verdict_fingerprint("f1", [])` → `norm_fingerprint("f1")`.
  - `verdict_fingerprint("f1", [{"fingerprint": "b"}, {"fingerprint": "a"}])` → `norm_fingerprint("a|b")`.
  - `verdict_fingerprint("", [])` → raises `ValueError`.
  - `verdict_fingerprint("f1", "notalist")` → raises `ValueError`.

---

### _attach_decision
- 拿到：`v: dict`, `d: dict`, `cur_fp: str`
- 交出：`dict` (decision metadata)
- 要做的事：
  - `state = "active" if d["fingerprint"] == cur_fp else "stale"`.
  - Return `{"status": d["status"], "reason": d["reason"], "state": state, "target_boundary": d.get("target_boundary")}`.
- 例子：
  - `_attach_decision({"finding_id":"f1"}, {"fingerprint":"abc","status":"accepted","reason":"ok"}, "abc")` → `{"status":"accepted","reason":"ok","state":"active","target_boundary":None}`.
  - Same with `cur_fp="xyz"` → `state="stale"`.

---

### apply_decisions
- 拿到：`verdicts: list[dict]`, `decisions: list[dict]`
- 交出：`list[dict]` (new list, original order, each verdict shallow-copied with `"decision"` key)
- 要做的事：
  - If `not is_dict_list(verdicts)` → raise `ValueError("verdicts must be a list of dict")`.
  - If `not is_dict_list(decisions)` → raise `ValueError("decisions must be a list of dict")`.
  - Build `index = {d["finding_id"]: d for d in decisions}` (last entry wins).
  - For each `v` in `verdicts`:
    - `cur_fp = verdict_fingerprint(v["finding_id"], v["evidence"])`.
    - `new_v = dict(v)`.
    - If `v["finding_id"] in index`: `new_v["decision"] = _attach_decision(v, index[v["finding_id"]], cur_fp)`.
    - Else: `new_v["decision"] = None`.
    - Append `new_v` to `out`.
  - Return `out`.
- 例子：
  - `apply_decisions([{"finding_id":"f1","evidence":[],"verdict":"unused_declaration"}], [])` → `[{"finding_id":"f1","evidence":[],"verdict":"unused_declaration","decision":None}]`.
  - With a matching decision whose fingerprint equals `verdict_fingerprint("f1", [])` → `decision.state == "active"`.
  - With a mismatched fingerprint → `decision.state == "stale"`.
  - `apply_decisions("x", [])` → raises `ValueError`.

---

### _validate_reconcile_lists
- 拿到：`facts: object`, `undecideds: object`, `coverage: object`, `decisions: object`
- 交出：`None`
- 要做的事：
  - If `not is_dict_list(facts)` → raise `ValueError("facts must be a list of dict")`.
  - If `not is_dict_list(undecideds)` → raise `ValueError("undecideds must be a list of dict")`.
  - If `not isinstance(coverage, dict)` → raise `ValueError("coverage must be a dict")`.
  - If `decisions is not None and not is_dict_list(decisions)` → raise `ValueError("decisions must be None or a list of dict")`.
- 例子：
  - `_validate_reconcile_lists([], [], {}, None)` → returns None.
  - `_validate_reconcile_lists("x", [], {}, None)` → raises `ValueError`.

---

### _validate_reconcile_opts
- 拿到：`mismatch_rules: object`, `reconcile_boundaries: object`
- 交出：`None`
- 要做的事：
  - If `not isinstance(mismatch_rules, (dict, type(None)))` → raise `ValueError("mismatch_rules must be None or a dict")`.
  - If `reconcile_boundaries is None`: return None.
  - If `not isinstance(reconcile_boundaries, list)` → raise `ValueError("reconcile_boundaries must be None or a list of non-empty str")`.
  - If `not all(map(is_nonempty_str, reconcile_boundaries))` → raise `ValueError("reconcile_boundaries must be None or a list of non-empty str")`.
- 例子：
  - `_validate_reconcile_opts(None, None)` → returns None.
  - `_validate_reconcile_opts({}, [])` → returns None.
  - `_validate_reconcile_opts({}, [""])` → raises `ValueError`.

---

### _validate_reconcile_inputs
- 拿到：`facts: object`, `undecideds: object`, `coverage: object`, `decisions: object`, `mismatch_rules: object`, `reconcile_boundaries: object`
- 交出：`None`
- 要做的事：
  - Call `_validate_reconcile_lists(facts, undecideds, coverage, decisions)`.
  - Call `_validate_reconcile_opts(mismatch_rules, reconcile_boundaries)`.
- 例子：
  - `_validate_reconcile_inputs([], [], {}, None, None, None)` → returns None.

---

### _has_repo_blind_spot
- 拿到：`coverage: dict`
- 交出：`bool`
- 要做的事：
  - Return `bool(coverage.get("unsupported")) or bool(coverage.get("partial_parse")) or bool(coverage.get("unreadable"))`.
- 例子：
  - `_has_repo_blind_spot({})` → `False`.
  - `_has_repo_blind_spot({"unsupported": [{"file":"x"}]})` → `True`.

---

### _target_boundaries
- 拿到：`facts: list[dict]`, `undecideds: list[dict]`, `reconcile_boundaries: list[str] | None`
- 交出：`list[str]`
- 要做的事：
  - If `reconcile_boundaries is not None`: return `list(reconcile_boundaries)`.
  - Otherwise: build `bs = {f["boundary"] for f in facts} | {u.get("boundary") for u in undecideds if u.get("boundary")}`; return `sorted(bs)`.
- 例子：
  - `_target_boundaries([], [], ["b"])` → `["b"]`.
  - `_target_boundaries([{"boundary":"b2"},{"boundary":"b1"}], [], None)` → `["b1","b2"]`.

---

### _case_both
- 拿到：`var: str`, `boundary: str`, `reads: list[dict]`, `decls: list[dict]`
- 交出：`dict` (verdict) (Verdict dict keys: `finding_id`, `var`, `boundary`, `verdict`, `evidence`, `rule_id`, `detail`, `required`, `decision` (evidence items carry `file`, `line`, `default`, `is_override`).)
- 要做的事：
  - `r_defs = set(map(lambda r: r.get("default"), reads)) - {None}`.
  - `non_ov = list(filter(lambda d: not d.get("is_override"), decls))`.
  - `d_defs = set(map(lambda d: d.get("default"), non_ov)) - {None}`.
  - If `all((bool(r_defs), bool(d_defs), r_defs.isdisjoint(d_defs)))` (non-empty and disjoint): return `make_verdict(var, boundary, "default_conflict", [reads[0], non_ov[0]], "core.default_conflict")`.
  - If `len(d_defs) > 1`: return `make_verdict(var, boundary, "default_conflict", non_ov[:2], "core.default_conflict")`.
  - Return `make_verdict(var, boundary, "aligned", [reads[0], decls[0]], "core.aligned")`.
- 例子：
  - reads `[{"default":"a"}]`, decls `[{"default":"b","is_override":False}]` → `default_conflict`.
  - reads `[{"default":None}]`, decls `[{"default":"dev","is_override":False},{"default":"prod","is_override":False}]` → `default_conflict`.
  - reads `[{"default":"a"}]`, decls `[{"default":"a","is_override":False}]` → `aligned`.

---

### _case_reads_only
- 拿到：`var: str`, `boundary: str`, `reads: list[dict]`, `mode: str = "service"`
- 交出：`dict` (verdict) (Verdict dict keys: `finding_id`, `var`, `boundary`, `verdict`, `evidence`, `rule_id`, `detail`, `required`, `decision`.)
- 要做的事：
  - `sorted_reads = sorted(reads, key=lambda r: (r["file"], r["line"]))`.
  - If `boundary == "os_builtin"`: return `make_verdict(var, boundary, "aligned", sorted_reads, "core.os_builtin_implicit")`.
  - `reqs = set(map(lambda r: r.get("required"), reads))`.
  - `req = True if True in reqs else (False if reqs == {False} else None)`.
  - If `(mode in ("cli", "library"), req is False) == (True, True)`: return `make_verdict(var, boundary, "aligned", sorted_reads, "core.optional_read_allowed", required=False)`.
  - Return `make_verdict(var, boundary, "missing_declaration", sorted_reads, "core.missing_declaration", required=req)`.
- 例子：
  - boundary `"os_builtin"`, reads `[{"required":True,"file":"a","line":1}]` → `aligned` (`rule_id="core.os_builtin_implicit"`).
  - reads `[{"required":True,"file":"a","line":1}]` → `missing_declaration`, `required=True`.
  - reads `[{"required":False,"file":"a","line":1}]` → `required=False`.
  - reads `[{"required":False,"file":"a","line":1}]`, `mode="cli"` → `aligned` (`rule_id="core.optional_read_allowed"`, `required=False`).
  - reads `[{"required":None,"file":"a","line":1}]` → `required=None`.

---

### _case_decls_only
- 拿到：`var: str`, `boundary: str`, `decls: list[dict]`, `has_bu: bool`, `has_repo_blind_spot: bool`
- 交出：`dict` (verdict) (Verdict dict keys: `finding_id`, `var`, `boundary`, `verdict`, `evidence`, `rule_id`, `detail`, `required`, `decision` (evidence items carry `file`, `line`).)
- 要做的事：
  - `implicit_rules = {"os_builtin": "core.os_builtin_implicit", "third_party_service": "core.third_party_implicit"}`.
  - If `boundary in implicit_rules`: return `make_verdict(var, boundary, "aligned", decls, implicit_rules[boundary])`.
  - If `has_bu`: return `make_verdict(var, boundary, "undecided", decls, "core.shadowed_by_undecided", DETAIL_SHADOWED)`.
  - If `has_repo_blind_spot`: return `make_verdict(var, boundary, "undecided", decls, "core.repo_blind_spot", DETAIL_REPO_BLIND)`.
  - Return `make_verdict(var, boundary, "unused_declaration", decls, "core.unused_declaration")`.
- 例子：
  - decls `[{"var":"X"}]`, `has_bu=True` → `undecided` with rule `core.shadowed_by_undecided`, evidence `decls` only.
  - decls `[{"var":"X"}]`, `has_bu=False`, `has_repo_blind_spot=True` → `undecided` with rule `core.repo_blind_spot`.
  - decls `[{"var":"X"}]`, both False → `unused_declaration`.
  - boundary `"os_builtin"` → `aligned` (`core.os_builtin_implicit`).
  - boundary `"third_party_service"` → `aligned` (`core.third_party_implicit`).

---

### _reconcile_one
- 拿到：`boundary: str`, `var: str`, `facts: list[dict]`, `undecideds: list[dict]`, `has_repo_blind_spot: bool`, `mode: str = "service"`
- 交出：`dict` (verdict) (Verdict dict keys: `finding_id`, `var`, `boundary`, `verdict`, `evidence`, `rule_id`, `detail`, `required`, `decision` (input facts carry `file`, `line`, `default`, `is_override`, `required`).)
- 要做的事：
  - `bf = list(filter(lambda f: f["boundary"] == boundary and f["var"] == var, facts))`.
  - `reads = list(filter(lambda f: f["role"] == "read", bf))`.
  - `decls = list(filter(lambda f: f["role"] in {"declare", "declare_commented"}, bf))`.
  - If `reads and decls`: return `_case_both(var, boundary, reads, decls)`.
  - If `reads`: return `_case_reads_only(var, boundary, reads, mode)`.
  - `matching = list(filter(lambda u: u.get("boundary") == boundary, undecideds))`.
  - If `decls`: return `_case_decls_only(var, boundary, decls, bool(matching), has_repo_blind_spot)`.
  - Return `make_verdict(var, boundary, "undecided", matching, "core.shadowed_by_undecided", DETAIL_SHADOWED)`.
- 例子：
  - facts with one read + one declare → `aligned`.
  - facts with only a read → `missing_declaration`.
  - facts with only a declare, no undecideds, no blind spot → `unused_declaration`.
  - facts with only a declare, matching undecided present → `undecided` (`core.shadowed_by_undecided`), evidence `decls` only.

---

### _build_runtime_mismatches
- 拿到：`facts: list[dict]`, `build_boundaries: list[str]`, `runtime_boundaries: list[str]`
- 交出：`list[dict]` (boundary_mismatch verdicts) (Verdict dict keys: `finding_id`, `var`, `boundary`, `verdict`, `evidence`, `rule_id`, `detail`, `required`, `decision`.)
- 要做的事：
  - `b_set, r_set, decl_roles = set(build_boundaries), set(runtime_boundaries), {"declare", "declare_commented"}`.
  - `b_decls, r_decls, r_reads = {}, set(), {}`.
  - Single loop `for f in facts:` using tuple equality (avoiding `and` branches):
    - `b, v, r = f["boundary"], f["var"], f["role"]`.
    - `if (b in b_set, r in decl_roles) == (True, True): b_decls.setdefault(v, f)`.
    - `if (b in r_set, r in decl_roles) == (True, True): r_decls.add((b, v))`.
    - `if (b in r_set, r) == (True, "read"): r_reads.setdefault((b, v), f)`.
  - `keys = sorted(filter(lambda k: k[1] in b_decls, set(r_reads) - r_decls))`.
  - Return `[make_verdict(v, rb, "boundary_mismatch", [b_decls[v], r_reads[(rb, v)]], "core.build_only_read_at_runtime", "declared in build boundary but only read at runtime") for rb, v in keys]`.
- 例子：
  - facts: build declare X, runtime read X, no runtime declare → one `boundary_mismatch` on runtime boundary.
  - facts: build declare X, runtime read X, runtime declare X → no mismatch.

---

### _public_secret_mismatches
- 拿到：`facts: list[dict]`, `public_boundaries: list[str]`, `secret_substrings: list[str]`
- 交出：`list[dict]` (boundary_mismatch verdicts) (Verdict dict keys: `finding_id`, `var`, `boundary`, `verdict`, `evidence`, `rule_id`, `detail`, `required`, `decision`.)
- 要做的事：
  - `seen = set()`, `out = []`.
  - For each `f` in `facts`:
    - If `f["boundary"] not in public_boundaries`: continue.
    - `key = (f["boundary"], f["var"])`.
    - If `key in seen`: continue.
    - If `any(sub in f["var"] for sub in secret_substrings)`: `seen.add(key)`; append `make_verdict(f["var"], f["boundary"], "boundary_mismatch", [f], "core.secret_in_public_boundary", detail="secret substring in public boundary")` to `out`.
  - Return `out`.
- 例子：
  - facts: public boundary var `DB_PASSWORD`, secret_substrings `["PASSWORD"]` → one `boundary_mismatch`.
  - facts: public boundary var `DB_HOST`, secret_substrings `["PASSWORD"]` → no mismatch.

---

### _cross_boundary_mismatches
- 拿到：`facts: list[dict]`, `mismatch_rules: dict | None`
- 交出：`list[dict]` (Verdict dict keys: `finding_id`, `var`, `boundary`, `verdict`, `evidence`, `rule_id`, `detail`, `required`, `decision`.)
- 要做的事：
  - If `mismatch_rules is None`: return `[]`.
  - `b = mismatch_rules.get("build_boundaries")`, `r = mismatch_rules.get("runtime_boundaries")`.
  - `p = mismatch_rules.get("public_boundaries")`, `s = mismatch_rules.get("secret_substrings")`.
  - `a = _build_runtime_mismatches(facts, b, r) if (b and r) else []`.
  - `c = _public_secret_mismatches(facts, p, s) if (p and s) else []`.
  - Return `a + c`.
- 例子：
  - `_cross_boundary_mismatches([], None)` → `[]`.
  - `_cross_boundary_mismatches([], {"build_boundaries":["b"],"runtime_boundaries":["r"]})` → `[]`.

---

### reconcile
- 拿到：`facts: list[dict]`, `undecideds: list[dict]`, `coverage: dict`, `decisions: list[dict] | None = None`, `mismatch_rules: dict | None = None`, `reconcile_boundaries: list[str] | None = None`, `mode: str = "service"`
- 交出：`list[dict]` (Each returned Verdict dict has keys: `finding_id`, `var`, `boundary`, `verdict`, `evidence`, `rule_id`, `detail`, `required`, `decision`.)
- 要做的事：精簡寫在 23 行內：
  - `_validate_reconcile_inputs(facts, undecideds, coverage, decisions, mismatch_rules, reconcile_boundaries)`.
  - If `mode not in ("service", "cli", "library")`: raise `ValueError("invalid mode")`.
  - `blind, b_set, out = _has_repo_blind_spot(coverage), set(_target_boundaries(facts, undecideds, reconcile_boundaries)), _cross_boundary_mismatches(facts, mismatch_rules)`.
  - `done = set(map(lambda v: (v["boundary"], v["var"]), out)) | set(map(lambda e: (e.get("boundary"), e.get("var")), sum(map(lambda v: v["evidence"], out), [])))`.
  - `pairs = sorted(set(map(lambda f: (f["boundary"], f["var"]), filter(lambda f: (f["boundary"] in b_set, f["role"] != "write") == (True, True), facts))) - done)`.
  - `out.extend(map(lambda bv: _reconcile_one(bv[0], bv[1], facts, undecideds, blind, mode), pairs))`; `out.sort(key=lambda v: (v["boundary"], v["var"]))`.
  - `occ, seen = {}, set()`.
  - `for u in sorted(undecideds, key=lambda u: (u.get("file", ""), u.get("line", 0), u.get("kind", ""), u.get("snippet", ""))):`:
    - `rel, line, kind, snip = u.get("file", "?"), u.get("line", 0), u.get("kind", "unresolved"), u.get("snippet", "")`.
    - `occ[(rel, kind)] = occ.get((rel, kind), 0) + 1`.
    - `fp, reason = next(filter(lambda x: isinstance(x, str), (u.get("fingerprint"), norm_fingerprint(snip)))), u.get("reason", kind)`.
    - `out.append({"finding_id": f"blind_spot::{rel}::{kind}#{occ[(rel, kind)]}", "var": None, "boundary": "blind_spot", "verdict": "undecided", "evidence": [{"file": rel, "line": line, "snippet": snip, "fingerprint": fp}], "rule_id": f"core.blind_spot.{kind}", "detail": {True: f"{reason}: {snip}", False: reason}[bool(snip)], "required": None, "decision": None})`.
  - `buckets = (("unsupported", "unsupported file type"), ("partial_parse", "partial parse"), ("unreadable", "unreadable file"))`.
  - `for label, bucket, it in sum(map(lambda bl: list(map(lambda x: (bl[1], bl[0], x), sorted(coverage.get(bl[0], []), key=lambda x: x.get("path", x.get("file", ""))))), buckets), []):`:
    - `rel, rule = next(filter(None, (it.get("path"), it.get("file"), "?"))), next(filter(None, (it.get("rule"), it.get("reason"), bucket)))`.
    - `fid, fp = f"blind_spot::{rel}", next(filter(lambda x: isinstance(x, str), (it.get("fingerprint"), norm_fingerprint(f"{rel}:{rule}"))))`.
    - `if fid not in seen: seen.add(fid); out.append({"finding_id": fid, "var": None, "boundary": "blind_spot", "verdict": "undecided", "evidence": [{"file": rel, "line": 1, "fingerprint": fp}], "rule_id": f"core.blind_spot.{rule}", "detail": f"{label} ({rule})", "required": None, "decision": None})`.
  - Return `apply_decisions(out, decisions) if decisions is not None else out`.
- 例子：
  - Minimal read-only boundary, no coverage blind spot → `missing_declaration`.
  - `reconcile("x", [], {}, None)` → raises `ValueError`.
  - With one undecided → variable verdicts first, then one `blind_spot` verdict appended.
  - With `coverage={"unsupported":[{"file":"x.xyz"}]}` → one `blind_spot` verdict appended.

---

### compute_exit_code
- 拿到：`verdicts: list[dict]`, `coverage: dict`
- 交出：`int` (0 or 1)
- 要做的事：
  - `if (is_dict_list(verdicts), isinstance(coverage, dict)) != (True, True): raise ValueError("invalid inputs")`.
  - `cov_total = sum(filter(None, map(coverage.get, ("unreadable_count", "undecided_count", "unsupported_count", "partial_parse_count"))))`.
  - `bs_count = len(list(filter(lambda v: v.get("boundary") == "blind_spot", verdicts)))`.
  - `if cov_total > bs_count: return 1`.
  - Loop `for v in verdicts:`:
    - `d = next(filter(lambda x: isinstance(x, dict), (v.get("decision"),)), {})`.
    - `if (v.get("verdict") == "aligned", d.get("state") == "active") == (False, False): return 1`.
  - Return `0`.
- 例子：
  - `compute_exit_code([{"verdict":"aligned"}], {})` → `0`.
  - `compute_exit_code([{"verdict":"missing_declaration"}], {})` → `1`.
  - `compute_exit_code([{"verdict":"missing_declaration","decision":{"state":"active"}}], {})` → `0`.
  - `compute_exit_code([], {"unreadable_count":1})` → `1`.
  - `compute_exit_code([{"boundary":"blind_spot","verdict":"undecided","decision":{"state":"active"}}], {"unreadable_count":1})` → `0`.
  - `compute_exit_code([{"boundary":"blind_spot","verdict":"undecided"}], {"unreadable_count":1})` → `1`.
  - `compute_exit_code("x", {})` → raises `ValueError`.
  - `compute_exit_code([], "x")` → raises `ValueError`.

### diff_inventories
- 拿到：`baseline_vars: dict`, `current_vars: dict`
- 交出：`dict` (`{"added": list[dict], "removed": list[dict], "unchanged_count": int}`)
- 要做的事：
  - Validate both maps in one loop `for m in (baseline_vars, current_vars):`:
    - `if not isinstance(m, dict): raise ValueError("invalid inventory")`.
    - `if not all(map(lambda kv: (isinstance(kv[0], str), isinstance(kv[1], list)) == (True, True), m.items())): raise ValueError("invalid inventory")`.
    - `if not all(map(lambda x: isinstance(x, str), sum(m.values(), []))): raise ValueError("invalid inventory")`.
  - Convert each map to a set of `(boundary, var)` pairs without nested comprehensions:
    - `to_pairs = lambda m: set(sum(map(lambda kv: list(zip([kv[0]] * len(kv[1]), kv[1])), m.items()), []))`.
    - `base_p, cur_p = to_pairs(baseline_vars), to_pairs(current_vars)`.
  - `fmt = lambda ps: list(map(lambda bv: {"boundary": bv[0], "var": bv[1]}, sorted(ps)))`.
  - Return `{"added": fmt(cur_p - base_p), "removed": fmt(base_p - cur_p), "unchanged_count": len(base_p & cur_p)}`.
- 例子：
  - `diff_inventories({"b":["X"]}, {"b":["X","Y"]})` → `{"added":[{"boundary":"b","var":"Y"}], "removed":[], "unchanged_count":1}`.
  - `diff_inventories("x", {})` → raises `ValueError`.

---

## Requirement Coverage
- 1: `verdict_fingerprint`
- 2: `apply_decisions`, `_attach_decision`
- 3: `reconcile`, `_validate_reconcile_lists`, `_validate_reconcile_opts`, `_validate_reconcile_inputs`, `_has_repo_blind_spot`, `_target_boundaries`, `_case_both`, `_case_reads_only`, `_case_decls_only`, `_reconcile_one`, `_build_runtime_mismatches`, `_public_secret_mismatches`, `_cross_boundary_mismatches`, `_undecided_verdicts`, `_coverage_blind_spot_verdicts`
- 4: `compute_exit_code`
- 5: `diff_inventories`
