"""Zunenv: deterministic, boundary-aware static env & config checker."""

from __future__ import annotations

import sys

from zunenv._loader import load_cli

__version__ = "0.2.0"
__all__ = ["__version__", "main", "run_cli"]

_HELP_TEXT = f"""zunenv {__version__} - deterministic, boundary-aware static env & config checker

Usage:
  zunenv check <repo> [--json]
  zunenv inventory <repo> [--json]
  zunenv scan <repo>
  zunenv decide <repo> <finding_id> --status <accepted|ignored|deferred> [--reason <text>]
  zunenv clear <repo> <finding_id>

Options:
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
