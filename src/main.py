"""Flet entry-point shim for ``flet run`` and ``flet build web``."""

from wordle_guru.gui.main import main, run

__all__ = ["main", "run"]

if __name__ == "__main__":
    raise SystemExit(run())
