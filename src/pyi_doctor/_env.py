"""What the building Python has, asked of a fresh interpreter.

PyInstaller runs as a separate process, so it sees what a newly started Python sees. The process that runs
pyi-doctor (the window in particular) can be out of date: a package installed after it started into a folder
that did not exist then (pip's per-user folder, ``%APPDATA%\\Python\\PythonXY\\site-packages``, created by a
"Defaulting to user installation" install) is not on its ``sys.path``. Checks that decide what the exe gets
therefore start ``sys.executable`` once; when that fails they fall back to this process.
"""

from __future__ import annotations

import importlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from typing import Dict, Iterable, List, Optional

_FIND = (
    "import importlib.util, json, sys\n"
    "out = {}\n"
    "for m in sys.argv[1:]:\n"
    "    try:\n"
    "        out[m] = importlib.util.find_spec(m) is not None\n"
    "    except Exception:\n"
    "        out[m] = None\n"
    "print(json.dumps(out))\n"
)

_DISTS = (
    "import json, sys\n"
    "from importlib import metadata\n"
    "out = {}\n"
    "for n in sys.argv[1:]:\n"
    "    try:\n"
    "        out[n] = metadata.version(n)\n"
    "    except Exception:\n"
    "        pass\n"
    "print(json.dumps(out))\n"
)


def _run(code: str, args: List[str], timeout: float = 60) -> Optional[dict]:
    # not -I / -s: those leave out the per-user site-packages, which PyInstaller does see
    try:
        proc = subprocess.run([sys.executable, "-c", code, *args], cwd=tempfile.gettempdir(),
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if proc.returncode != 0:
            return None
        lines = proc.stdout.decode("utf-8", "replace").strip().splitlines()
        return json.loads(lines[-1]) if lines else None
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def refresh() -> None:
    """Let this process see packages installed after it started (new per-user folder, stale caches)."""
    import site

    importlib.invalidate_caches()
    try:
        user = site.getusersitepackages()
        if site.ENABLE_USER_SITE and user and user not in sys.path:
            import os

            if os.path.isdir(user):
                site.addsitedir(user)
    except Exception:  # noqa: BLE001 - best effort
        pass


def find(modules: Iterable[str]) -> Dict[str, Optional[bool]]:
    """``{module: found}`` for top-level modules, as a newly started ``sys.executable`` sees them.

    ``None`` means it could not be told (the lookup itself raised).
    """
    mods = [m for m in dict.fromkeys(modules) if m and m.isidentifier()]
    if not mods:
        return {}
    got = _run(_FIND, mods)
    if isinstance(got, dict) and all(m in got for m in mods):
        return {m: got[m] for m in mods}
    refresh()
    out: Dict[str, Optional[bool]] = {}
    for m in mods:
        try:
            out[m] = importlib.util.find_spec(m) is not None
        except (ImportError, ValueError):
            out[m] = None
    return out


def versions(dists: Iterable[str]) -> Dict[str, str]:
    """``{distribution: version}`` for the installed ones among ``dists`` (fresh interpreter, then this one)."""
    names = list(dict.fromkeys(dists))
    got = _run(_DISTS, names)
    if isinstance(got, dict):
        return {k: str(v) for k, v in got.items()}
    refresh()
    from importlib import metadata

    out = {}
    for n in names:
        try:
            out[n] = metadata.version(n)
        except Exception:  # noqa: BLE001
            pass
    return out


# OpenCV is published as four packages that all install the same ``cv2`` folder. With more than one installed
# (common: mediapipe pulls opencv-contrib-python next to an existing opencv-python) they overwrite each other's
# files; when their versions differ, ``cv2`` can fail to import or miss functions, in the exe as well.
OPENCV_DISTS = ("opencv-python", "opencv-contrib-python", "opencv-python-headless", "opencv-contrib-python-headless")


def opencv_conflict() -> Dict[str, str]:
    """Installed OpenCV packages when more than one is installed, else ``{}``."""
    got = versions(OPENCV_DISTS)
    return got if len(got) > 1 else {}


def opencv_keep(installed: Dict[str, str]) -> str:
    """The one package to keep: contrib if any (it has everything the others have), with a GUI if any has one."""
    names = set(installed)
    contrib = any("contrib" in n for n in names)
    gui = any(not n.endswith("-headless") for n in names)
    return ("opencv-contrib-python" if contrib else "opencv-python") + ("" if gui else "-headless")


def fix_opencv(timeout: float = 900) -> tuple:
    """Leave exactly one OpenCV package: uninstall all of them, then install the one to keep, same version.

    Returns ``(changed, text)``; ``changed`` is False when there was nothing to fix or it failed.
    """
    installed = opencv_conflict()
    if not installed:
        return False, ""
    keep = opencv_keep(installed)
    ver = installed.get(keep) or max(installed.values(), key=lambda v: [int(x) for x in v.split(".") if x.isdigit()])
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    log = [f"OpenCV installed more than once ({', '.join(f'{k} {v}' for k, v in sorted(installed.items()))}); "
           f"keeping only {keep} {ver}"]
    try:
        p1 = subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", *sorted(installed)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, creationflags=flags)
        log.append(p1.stdout.decode("utf-8", "replace").strip().splitlines()[-1:][0] if p1.stdout else "")
        p2 = subprocess.run([sys.executable, "-m", "pip", "install", f"{keep}=={ver}"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout, creationflags=flags)
        tail = p2.stdout.decode("utf-8", "replace").strip().splitlines()[-2:] if p2.stdout else []
        log += tail
        if p2.returncode != 0:  # the exact version could not be installed: newest instead
            p3 = subprocess.run([sys.executable, "-m", "pip", "install", keep], stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=timeout, creationflags=flags)
            log += p3.stdout.decode("utf-8", "replace").strip().splitlines()[-2:] if p3.stdout else []
            if p3.returncode != 0:
                return False, "\n".join(x for x in log if x)
    except (OSError, subprocess.SubprocessError) as exc:
        log.append(str(exc))
        return False, "\n".join(x for x in log if x)
    refresh()
    return True, "\n".join(x for x in log if x)
