import re
from model import is_nonempty_str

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
    "PATH",
    "HOME",
    "USER",
    "USERNAME",
    "LOGNAME",
    "SHELL",
    "PWD",
    "OLDPWD",
    "TERM",
    "COLORTERM",
    "NO_COLOR",
    "FORCE_COLOR",
    "CLICOLOR",
    "CLICOLOR_FORCE",
    "TZ",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "TMPDIR",
    "TEMP",
    "TMP",
    "CI",
    "NODE_ENV",
    "NODE_OPTIONS",
    "PYTHONPATH",
    "PYTHONUNBUFFERED",
    "PYTHONDONTWRITEBYTECODE",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "NO_PROXY",
    "ALL_PROXY",
    "http_proxy",
    "https_proxy",
    "no_proxy",
    "all_proxy",
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "REQUESTS_CA_BUNDLE",
    "CURL_CA_BUNDLE",
    "XDG_CONFIG_HOME",
    "XDG_DATA_HOME",
    "XDG_CACHE_HOME",
    "XDG_STATE_HOME",
    "EDITOR",
    "VISUAL",
    "PAGER",
    "HOSTNAME",
    "USERPROFILE",
    "APPDATA",
    "LOCALAPPDATA",
    "SYSTEMROOT",
    "COMSPEC",
    "OUT_DIR",
    "RUST_LOG",
    "RUST_BACKTRACE",
    "NETRC",
    "NEXT_TELEMETRY_DISABLED",
    "VERCEL",
    "VERCEL_ENV",
    "VERCEL_URL",
    "WSL_DISTRO_NAME",
    "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_SYSTEM",
    "CUDA_VISIBLE_DEVICES",
})

KNOWN_INFRA_IMAGES = frozenset({
    "postgres",
    "postgresql",
    "postgis",
    "mysql",
    "mariadb",
    "redis",
    "valkey",
    "clickhouse",
    "clickhouse-server",
    "mongo",
    "mongodb",
    "nginx",
    "caddy",
    "traefik",
    "haproxy",
    "adminer",
    "pgadmin",
    "pgadmin4",
    "mailcatcher",
    "mailpit",
    "mailhog",
    "minio",
    "rabbitmq",
    "kafka",
    "zookeeper",
    "elasticsearch",
    "opensearch",
    "grafana",
    "prometheus",
    "memcached",
    "nats",
    "localstack",
    "alpine",
    "busybox",
    "ubuntu",
    "debian",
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
    extra_hit = extra_external is not None and name in extra_external
    return name in BUILTIN_EXACT or name.startswith(BUILTIN_PREFIXES) or extra_hit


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
