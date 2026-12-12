"""Zunenv: deterministic, boundary-aware static env & config checker."""

from __future__ import annotations

import importlib.metadata
import sys

from zunenv._loader import load_cli

try:
    __version__ = importlib.metadata.version("zunenv")
except importlib.metadata.PackageNotFoundError:
    __version__ = "0.2.1"

__all__ = ["__version__", "main", "run_cli"]

_HELP_TEXT = f"""zunenv {__version__} - deterministic, boundary-aware static env & config checker

Usage:
  zunenv check <repo> [--json] [--mode <service|cli|library>]
  zunenv inventory <repo> [--json] [--mode <service|cli|library>]
  zunenv scan <repo> [--json] [--mode <service|cli|library>]
  zunenv decide <repo> <finding_id> --status <accepted|ignored_optional|external|assigned_boundary> --reason <text> [--boundary <name>] [--json]
  zunenv clear <repo> <finding_id> [--json]

Options:
  --mode <mode>  service (default: require all env vars), cli or library (allow optional vars with defaults)
  -h, --help     Show this help message and exit
  -V, --version  Show version and exit
"""


def run_cli(argv: list[str]) -> dict:
    return load_cli().run_cli(argv)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if not args:
        sys.stderr.write(_HELP_TEXT)
        return 2
    if args[0] in ("-h", "--help", "help") or (len(args) >= 2 and args[1] in ("-h", "--help")):
        sys.stdout.write(_HELP_TEXT)
        return 0
    if args[0] in ("-V", "--version"):
        sys.stdout.write(f"zunenv {__version__}\n")
        return 0
    return load_cli().main(args)
