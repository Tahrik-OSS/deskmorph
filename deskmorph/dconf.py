"""Thin wrapper around the `dconf` command line tool.

dconf works on raw paths, so it can write settings of Shell extensions whose
GSettings schemas are not installed system-wide. All values are GVariant text.
"""

from __future__ import annotations

import configparser
import io
import shutil
import subprocess
from typing import Callable, Iterable

Runner = Callable[..., subprocess.CompletedProcess]


class DconfError(RuntimeError):
    pass


class Dconf:
    def __init__(self, runner: Runner | None = None, binary: str | None = None):
        self._run = runner or subprocess.run
        self._bin = binary or shutil.which("dconf") or "dconf"

    def _call(self, *args: str, stdin: str | None = None) -> str:
        proc = self._run(
            [self._bin, *args],
            input=stdin,
            capture_output=True,
            text=True,
            check=False,
        )
        if proc.returncode != 0:
            raise DconfError(f"dconf {' '.join(args)} failed: {proc.stderr.strip()}")
        return proc.stdout

    def read(self, key: str) -> str | None:
        out = self._call("read", key).strip()
        return out or None

    def write(self, key: str, value: str) -> None:
        self._call("write", key, value)

    def reset(self, key: str) -> None:
        self._call("reset", key)

    def reset_dir(self, path: str) -> None:
        self._call("reset", "-f", _dir(path))

    def dump(self, path: str) -> str:
        return self._call("dump", _dir(path))

    def load(self, path: str, ini_text: str) -> None:
        if ini_text.strip():
            self._call("load", _dir(path), stdin=ini_text)


def _dir(path: str) -> str:
    return path if path.endswith("/") else path + "/"


def gv_str(value: str) -> str:
    """Quote a Python string as a GVariant string literal."""
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def gv_strv(values: Iterable[str]) -> str:
    return "[" + ", ".join(gv_str(v) for v in values) + "]"


def parse_strv(text: str | None) -> list[str]:
    """Parse a GVariant string array as printed by dconf (e.g. "['a', 'b']")."""
    if not text:
        return []
    text = text.strip()
    if text.startswith("@as"):
        text = text[3:].strip()
    if not text.startswith("["):
        return []
    import ast

    try:
        value = ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return []
    return [str(v) for v in value]


def parse_dump(text: str) -> dict[str, dict[str, str]]:
    """Parse `dconf dump` output into {section: {key: gvariant_text}}."""
    parser = configparser.RawConfigParser(
        strict=False, interpolation=None, delimiters=("=",), comment_prefixes=("#",)
    )
    parser.optionxform = str  # keep key case
    parser.read_string(text)
    return {s: dict(parser.items(s)) for s in parser.sections()}


def format_dump(data: dict[str, dict[str, str]]) -> str:
    out = io.StringIO()
    for section, items in data.items():
        if not items:
            continue
        out.write(f"[{section}]\n")
        for k, v in items.items():
            out.write(f"{k}={v}\n")
        out.write("\n")
    return out.getvalue()
