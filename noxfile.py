"""Scripting of development related tasks."""

import tempfile

from nox import Session, options
from nox_uv import session

options.default_venv_backend = "uv"


@session(
    python=["3.13", "3.14"],
    uv_groups=["dev"],
)
def test(s: Session) -> None:
    """Run automated tests."""
    s.run("pytest")


@session(
    uv_all_groups=True,
    uv_all_extras=True,
)
def lint(s: Session) -> None:
    """Run linters and similar for code quality."""
    s.run("prek", "run", "--all-files")
    s.run("ty", "check")


@session
def build(s: Session) -> None:
    """Build as python package."""
    s.install("build")
    s.run("python", "-m", "build")


@session(
    uv_groups=["build"],
    uv_extras=["gui"],
)
def build_web(s: Session) -> None:
    """Build static Flet web app into build/web."""
    with tempfile.TemporaryDirectory() as tmpdir:
        s.run("uv", "build", "--wheel", "--out-dir", tmpdir, external=True)
    s.run(
        "flet",
        "build",
        "web",
        "--yes",
        "--route-url-strategy",
        "hash",
        *s.posargs,
    )
