"""2.2.3: PyInstaller installed by pyi-doctor where pip refuses it (Python 3.16)."""

import subprocess
import sys
import types

from pyi_doctor import _env


def test_requirement_follows_python(monkeypatch):
    for ver, want in [((3, 16), "pyinstaller>=6.21"), ((3, 15), "pyinstaller>=6.21"),
                      ((3, 14), "pyinstaller>=6.15"), ((3, 13), "pyinstaller>=6.10"), ((3, 9), "pyinstaller>=6.0")]:
        monkeypatch.setattr(sys, "version_info", (*ver, 0, "final", 0))
        assert _env.pyinstaller_requirement() == want


def test_ensure_pyinstaller_present(monkeypatch):
    monkeypatch.setattr(_env.importlib.util, "find_spec", lambda name: object())
    monkeypatch.setattr(_env, "_pip_cmd", lambda *a, **k: (_ for _ in ()).throw(AssertionError("pip called")))
    assert _env.ensure_pyinstaller() is None


def test_ensure_pyinstaller_installs_ignoring_requires_python(monkeypatch):
    state = {"installed": False}
    calls = []

    def find_spec(name):
        if name == "pip":
            return object()
        return object() if state["installed"] else None

    def pip_cmd(args, timeout):
        calls.append(args)
        state["installed"] = True
        return subprocess.CompletedProcess(args, 0, "ok")

    monkeypatch.setattr(_env.importlib.util, "find_spec", find_spec)
    monkeypatch.setattr(_env, "_pip_cmd", pip_cmd)
    assert _env.ensure_pyinstaller() is None
    assert calls and "--ignore-requires-python" in calls[0] and calls[0][-1].startswith("pyinstaller>=")


def test_ensure_pyinstaller_reports_failure(monkeypatch):
    monkeypatch.setattr(_env.importlib.util, "find_spec", lambda name: object() if name == "pip" else None)
    monkeypatch.setattr(_env, "_pip_cmd", lambda args, timeout: subprocess.CompletedProcess(args, 1, "ERROR: nope"))
    err = _env.ensure_pyinstaller()
    assert err and "could not install PyInstaller" in err and "nope" in err


def test_dependency_marker_excludes_316():
    import pathlib
    import re

    text = (pathlib.Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    deps = re.findall(r'"(pyinstaller[^"]*;[^"]*)"', text)
    assert deps and all("python_version" in d for d in deps)
    assert not any(">= '3.15'" in d or ">= '3.16'" in d for d in deps)
