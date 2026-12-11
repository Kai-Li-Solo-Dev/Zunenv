# rules_default — Design

Pure, zero-I/O classification rule set. All constants live in `import.txt`; every
function below is a small pure helper. No function reads disk, spawns processes,
or calls the network.

## Shared conventions

- All `ValueError` messages are fixed strings listed per function.
- Path normalization is always `rel_path.replace("\\", "/")` before splitting on `/`.
- `classify_compose_service` returns a plain `dict` with exactly the keys
  `boundary`, `rule_id`, `undecided`.

### _validate_extra_external
- 拿到：`extra_external: list[str] | None`
- 交出：`None` (raises `ValueError` on bad input)
- 要做的事：if `extra_external is None` return None; if `not isinstance(extra_external, list)` raise `ValueError("extra_external must be None or list[str]")`; loop over each element `x` and if `not isinstance(x, str)` raise `ValueError("extra_external must be None or list[str]")`; return None.
- 例子：`None` → None; `["FOO"]` → None; `"FOO"` → ValueError; `["FOO", 1]` → ValueError.

### is_builtin_var
- 拿到：`name: str`, `extra_external: list[str] | None = None`
- 交出：`bool`
- 要做的事：if `not isinstance(name, str)` raise `ValueError("name must be a str")`; call `_validate_extra_external(extra_external)`; if `name in BUILTIN_EXACT` return True; if `name.startswith(BUILTIN_PREFIXES)` return True; return `extra_external is not None and name in extra_external`.
- 例子：`("PATH")` → True; `("GITHUB_TOKEN")` → True; `("VITE_API_URL")` → False; `("MY_VAR", ["MY_VAR"])` → True; `("MY_VAR", None)` → False; `(123)` → ValueError.

### is_frontend_var
- 拿到：`name: str`
- 交出：`bool`
- 要做的事：if `not isinstance(name, str)` raise `ValueError("name must be a str")`; return `name.startswith(FRONTEND_PREFIXES)`.
- 例子：`("VITE_API_URL")` → True; `("NEXT_PUBLIC_SITE")` → True; `("PUBLIC_BASE")` → True; `("DATABASE_URL")` → False; `(None)` → ValueError.

### is_test_path
- 拿到：`rel_path: str`
- 交出：`bool`
- 要做的事：if `not isinstance(rel_path, str)` raise `ValueError("rel_path must be a str")`; `parts = rel_path.replace("\\", "/").split("/")`; `base = parts[-1].lower()`; return `any((bool(TEST_DIR_SEGMENTS.intersection(parts[:-1])), base.startswith(("test_", "test-")), base.endswith(TEST_BASENAME_SUFFIXES), "playwright" in base, ".test." in base))`.
- 例子：`("tests/unit/foo.py")` → True; `("src/__tests__/a.js")` → True; `("test_api.py")` → True; `("app.test.ts")` → True; `("e2e/login.spec.ts")` → True; `("src/main.py")` → False; `("src\\tests\\a.py")` → True; `(None)` → ValueError.

### is_override_config_path
- 拿到：`rel_path: str`
- 交出：`bool`
- 要做的事：if `not isinstance(rel_path, str)` raise `ValueError("rel_path must be a str")`; `base = rel_path.replace("\\", "/").rsplit("/", 1)[-1].lower()`; if `base == ".env.local"` return True; if `base.endswith(OVERRIDE_SUFFIXES)` return True; return `base.startswith(".env.") and base.endswith(".local")`.
- 例子：`("compose.override.yml")` → True; `("docker-compose.dev.yaml")` → True; `(".env.local")` → True; `(".env.staging.local")` → True; `(".env.example")` → False; `("compose.yml")` → False; `(None)` → ValueError.

### classify_unsupported_file
- 拿到：`rel_path: str`
- 交出：`str | None`
- 要做的事：if `not isinstance(rel_path, str)` raise `ValueError("rel_path must be a str")`; `parts = rel_path.replace("\\", "/").lower().split("/")`; `base = parts[-1]`; `k8s_hit = base.endswith(YAML_SUFFIXES) and bool(K8S_DIR_SEGMENTS.intersection(parts[:-1]))`; `rules = ((base.endswith(SHELL_SUFFIXES), "unsupported_shell"), (base.endswith(".go"), "unsupported_go"), (base.endswith(TERRAFORM_SUFFIXES), "unsupported_terraform"), (k8s_hit, "unsupported_k8s_helm"))`; loop `for hit, kind in rules:` and `if hit: return kind`; return None.
- 例子：`("scripts/deploy.sh")` → `"unsupported_shell"`; `("cmd/main.go")` → `"unsupported_go"`; `("infra/main.tf")` → `"unsupported_terraform"`; `("k8s/deploy.yaml")` → `"unsupported_k8s_helm"`; `("helm/values.yml")` → `"unsupported_k8s_helm"`; `("compose.yml")` → None; `("src/app.py")` → None; `(None)` → ValueError.

### _validate_compose_scalars
- 拿到：`service_name: str`, `has_build: bool`, `image: str | None`, `repo_name: str`
- 交出：`None` (raises `ValueError` on bad input)
- 要做的事：using `is_nonempty_str` imported from `model` (in `import.txt`), build `checks = ((not is_nonempty_str(service_name), "service_name must be a non-empty str"), (not is_nonempty_str(repo_name), "repo_name must be a non-empty str"), (not isinstance(has_build, bool), "has_build must be a bool"), (not isinstance(image, (str, type(None))), "image must be None or str"))`; loop `for bad, msg in checks:` and `if bad: raise ValueError(msg)`; return None.
- 例子：`("web", True, None, "myrepo")` → None; `("", True, None, "myrepo")` → ValueError("service_name must be a non-empty str"); `("web", 1, None, "myrepo")` → ValueError("has_build must be a bool"); `("web", True, 5, "myrepo")` → ValueError("image must be None or str").

### _validate_service_owners
- 拿到：`service_owners: dict | None`
- 交出：`None` (raises `ValueError` on bad input)
- 要做的事：if `service_owners is None` return None; if `not isinstance(service_owners, dict)` raise `ValueError("service_owners must be None or dict[str, str]")`; loop `for k, v in service_owners.items()` and if `not isinstance(k, str) or not isinstance(v, str)` raise `ValueError("service_owners must be None or dict[str, str]")`; return None.
- 例子：`None` → None; `{"web": "app_runtime"}` → None; `["web"]` → ValueError; `{"web": 1}` → ValueError; `{1: "app"}` → ValueError.

### _image_parts
- 拿到：`image: str`
- 交出：`tuple[str, str]` — `(img, last_seg)`, both lowercased
- 要做的事：`s = image.strip().strip('"').strip("'")`; `s = s.split("@", 1)[0]`; `segments = s.split("/")`; `last = segments[-1].split(":", 1)[0]`; `img = "/".join(segments[:-1] + [last]).lower()`; return `(img, last.lower())`.
- 例子：`("postgres:16")` → `("postgres", "postgres")`; `("docker.io/library/redis@sha256:abc")` → `("docker.io/library/redis", "redis")`; `("localhost:5000/app")` → `("localhost:5000/app", "app")`; `('"nginx:latest"')` → `("nginx", "nginx")`.

### _is_known_infra
- 拿到：`img: str`, `last_seg: str`
- 交出：`bool`
- 要做的事：if `last_seg in KNOWN_INFRA_IMAGES` return True; return `any(seg in KNOWN_INFRA_IMAGES for seg in img.split("/"))`.
- 例子：`("postgres", "postgres")` → True; `("docker.io/library/redis", "redis")` → True; `("myorg/myapp", "myapp")` → False.

### _classify_compose_image
- 拿到：`image: str`, `repo_name: str`
- 交出：`dict` with keys `boundary`, `rule_id`, `undecided`
- 要做的事：`img, last_seg = _image_parts(image)`; if `_is_known_infra(img, last_seg)` return `{"boundary": "third_party_service", "rule_id": "default.known_infra_image", "undecided": False}`; if `"${" in image` return `{"boundary": "app_runtime", "rule_id": "default.compose_image_template", "undecided": False}`; `rn = repo_name.strip().lower().replace("_", "-")`; if `rn in img or last_seg == rn` return `{"boundary": "app_runtime", "rule_id": "default.compose_self_image", "undecided": False}`; return `{"boundary": None, "rule_id": "default.unknown_service_owner", "undecided": True}`.
- 例子：`("postgres:16", "shop")` → third_party_service / `default.known_infra_image`; `("${REGISTRY}/api:1", "shop")` → app_runtime / `default.compose_image_template`; `("ghcr.io/me/shop-api:1", "shop")` → app_runtime / `default.compose_self_image`; `("ghcr.io/other/thing:1", "shop")` → boundary None / `default.unknown_service_owner` / undecided True.

### classify_compose_service
- 拿到：`service_name: str`, `has_build: bool`, `image: str | None`, `repo_name: str`, `service_owners: dict | None = None`
- 交出：`dict` with keys `boundary`, `rule_id`, `undecided`
- 要做的事：call `_validate_compose_scalars(service_name, has_build, image, repo_name)`; call `_validate_service_owners(service_owners)`; `owners = service_owners or {}`; if `service_name in owners`: return `{"boundary": owners[service_name], "rule_id": "config.service_owner_override", "undecided": False}`; if `TEST_SERVICE_PATTERN.search(service_name.lower())`: return `{"boundary": "test", "rule_id": "default.test_service", "undecided": False}`; if `has_build`: return `{"boundary": "app_runtime", "rule_id": "default.compose_build", "undecided": False}`; if `image`: return `_classify_compose_image(image, repo_name)`; return `{"boundary": "app_runtime", "rule_id": "default.compose_default_app", "undecided": False}`.
- 例子：`("web", True, None, "shop")` → app_runtime / `default.compose_build`; `("web", False, None, "shop")` → app_runtime / `default.compose_default_app`; `("playwright", False, "mcr.microsoft.com/playwright:v1", "shop")` → test / `default.test_service`; `("db", False, "postgres:16", "shop")` → third_party_service / `default.known_infra_image`; `("web", False, "ghcr.io/me/shop:1", "shop")` → app_runtime / `default.compose_self_image`; `("web", False, "ghcr.io/x/y:1", "shop")` → boundary None / `default.unknown_service_owner` / undecided True; `("web", True, None, "shop", {"web": "frontend_build"})` → frontend_build / `config.service_owner_override`; `("", True, None, "shop")` → ValueError.

### default_mismatch_rules
- 拿到：無
- 交出：`dict`
- 要做的事：return `{"build_boundaries": ["container_build"], "runtime_boundaries": ["app_runtime"], "public_boundaries": ["frontend_build"], "secret_substrings": list(SECRET_SUBSTRINGS)}`.
- 例子：`()` → `{"build_boundaries": ["container_build"], "runtime_boundaries": ["app_runtime"], "public_boundaries": ["frontend_build"], "secret_substrings": ["SECRET", "PASSWORD", "PRIVATE_KEY", "API_KEY", "TOKEN", "PASSWD"]}`.

## Requirement Coverage
- 1: constants in `import.txt` (`RULE_SET_NAME`, `RULE_SET_VERSION`, `DEFAULT_BOUNDARIES`, `FRONTEND_PREFIXES`, `BUILTIN_PREFIXES`, `BUILTIN_EXACT`, `KNOWN_INFRA_IMAGES`, `TEST_SERVICE_TOKENS`, `SECRET_SUBSTRINGS`); consumed by `is_builtin_var`, `is_frontend_var`, `classify_compose_service`, `default_mismatch_rules`
- 2: `is_builtin_var`, `is_frontend_var`, `_validate_extra_external`
- 3: `is_test_path`, `is_override_config_path`, `classify_unsupported_file`
- 4: `classify_compose_service`, `_validate_compose_scalars`, `_validate_service_owners`, `_classify_compose_image`, `_image_parts`, `_is_known_infra`
- 5: `default_mismatch_rules`
