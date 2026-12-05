"""Native libraries that PyInstaller does not see.

Some packages load a DLL / shared library from their own folder at run time
(``ctypes``, ``importlib.resources``) instead of importing an extension module,
for example ``mediapipe`` (``mediapipe/tasks/c/libmediapipe.dll``). Without a
PyInstaller hook for the package, the library is left out and the feature fails
only in the exe, often first when it is used.

* :func:`auto_collect`: before the build, packages the app imports that have
  such libraries and no hook; the build adds ``--collect-all`` for them.
* :func:`missing_in_bundle`: after the build, libraries of bundled packages
  that are not in the onedir folder. Qt bindings are skipped: their hooks
  bundle only the Qt modules the app uses, on purpose.
* :func:`qt_platform_missing`: after the build, Qt bindings whose GUI module is
  bundled without a platform plugin (the exe cannot open a window).

Heuristics: a package can ship libraries it never loads.
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set

LIB_SUFFIXES = (".dll", ".so", ".dylib")
_SKIP_DIRS = {"tests", "test", "testing", "__pycache__", "include", "examples", "docs"}
_MAX_FILES = 20000

# Their PyInstaller hooks bundle only the Qt modules the app uses; the other Qt DLLs are left out on purpose.
QT_BINDINGS = ("PySide6", "PyQt6", "PySide2", "PyQt5")


def _package_dir(pkg: str) -> Optional[Path]:
    try:
        spec = importlib.util.find_spec(pkg)
    except (ImportError, ValueError):
        return None
    if spec is None or not spec.submodule_search_locations:
        return None
    for loc in spec.submodule_search_locations:
        p = Path(loc)
        if p.is_dir():
            return p
    return None


def _is_stdlib(pkg: str) -> bool:
    names = getattr(sys, "stdlib_module_names", ())
    return pkg in names


def _is_extension(name: str) -> bool:
    return any(name.endswith(s) for s in importlib.machinery.EXTENSION_SUFFIXES)


def package_libraries(pkg: str) -> List[Path]:
    """Native libraries inside the installed package ``pkg`` that are not Python extension modules."""
    root = _package_dir(pkg)
    if root is None:
        return []
    out: List[Path] = []
    n = 0
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            entries = list(d.iterdir())
        except OSError:
            continue
        for p in entries:
            n += 1
            if n > _MAX_FILES:
                return out
            if p.is_dir():
                if p.name.lower() not in _SKIP_DIRS:
                    stack.append(p)
                continue
            low = p.name.lower()
            if (low.endswith(LIB_SUFFIXES) or ".so." in low) and not _is_extension(p.name):
                out.append(p)
    return sorted(out)


def _hook_dirs() -> List[Path]:
    dirs = []
    for mod, subs in (("PyInstaller", ("hooks",)), ("_pyinstaller_hooks_contrib", ("stdhooks", "hooks/stdhooks"))):
        base = _package_dir(mod)
        if base is None:
            continue
        for s in subs:
            d = base / s
            if d.is_dir():
                dirs.append(d)
    return dirs


def has_hook(pkg: str) -> bool:
    """PyInstaller (or pyinstaller-hooks-contrib) has a hook for ``pkg`` or one of its subpackages."""
    for d in _hook_dirs():
        if (d / f"hook-{pkg}.py").is_file() or any(d.glob(f"hook-{pkg}.*.py")):
            return True
    return False


def auto_collect(modules: Iterable[str], *, skip: Iterable[str] = ()) -> List[str]:
    """Top-level packages in ``modules`` with native libraries and no hook (sorted)."""
    skip_set = {s.split(".")[0] for s in skip}
    out = []
    for m in sorted({m.split(".")[0] for m in modules}):
        if not m or m in skip_set or _is_stdlib(m) or not m.isidentifier():
            continue
        if package_libraries(m) and not has_hook(m):
            out.append(m)
    return out


def missing_in_bundle(packages: Iterable[str], folder: Path) -> Dict[str, List[str]]:
    """``{package: [library file names]}`` for libraries of ``packages`` not found anywhere in ``folder``."""
    folder = Path(folder)
    if not folder.is_dir():
        return {}
    have: Set[str] = {p.name.lower() for p in folder.rglob("*") if p.is_file()}
    out: Dict[str, List[str]] = {}
    for pkg in sorted(set(packages)):
        if _is_stdlib(pkg) or not pkg.isidentifier() or pkg in QT_BINDINGS:
            continue
        miss = sorted({p.name for p in package_libraries(pkg) if p.name.lower() not in have})
        if miss:
            out[pkg] = miss
    return out


def qt_platform_missing(packages: Iterable[str], folder: Path) -> List[str]:
    """Qt bindings in ``packages`` whose ``QtGui`` module is in ``folder`` but no ``platforms`` plugin is.

    Without a platform plugin (``qwindows.dll``, ``libqxcb.so``, ``libqcocoa.dylib``) a Qt GUI app stops at start
    with "no Qt platform plugin could be initialized". PyInstaller leaves the plugins out when importing the Qt
    module failed in the building Python (its hook then cannot find the plugin folder) and still finishes the build.
    """
    folder = Path(folder)
    out: List[str] = []
    for pkg in sorted(set(packages) & set(QT_BINDINGS)):
        roots = [d for d in (folder / pkg, folder / "_internal" / pkg) if d.is_dir()]
        if not roots:
            continue
        files = [p for r in roots for p in r.rglob("*") if p.is_file()]
        has_gui = any(p.name.split(".")[0] == "QtGui" and not p.name.endswith((".pyi", ".py")) for p in files)
        has_platform = any(p.parent.name == "platforms" for p in files)
        if has_gui and not has_platform:
            out.append(pkg)
    return out
