"""Zunenv: deterministic, boundary-aware static env & config checker."""

from __future__ import annotations

from zunenv._loader import load_cli

__version__ = "0.2.0"
__all__ = ["__version__", "main", "run_cli"]


def run_cli(argv: list[str]) -> dict:
    return load_cli().run_cli(argv)


def main(argv: list[str] | None = None) -> int:
    return load_cli().main(argv)
