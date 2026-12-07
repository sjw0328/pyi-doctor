"""Build with another Python version than the one running pyi-doctor: ``build --python 3.14``.

PyInstaller puts the Python that runs the build into the exe, and the app's
bytecode is compiled by that Python, so the exe's Python version is always the
build Python's. To make an exe for another version, pyi-doctor:

1. finds that Python (Windows ``py`` launcher, ``pythonX.Y`` on ``PATH``,
   or a Python already installed by uv), or downloads it with
   `uv <https://docs.astral.sh/uv/>`_ (python-build-standalone builds); uv
   itself is installed from PyPI into the pyi-doctor cache when it is missing;
2. makes a virtual environment for it in the cache
   (``~/.cache/pyi-doctor/envs/<version>``) with PyInstaller and the app's
   packages;
3. runs the same ``pyi-doctor build`` command there (this copy of pyi-doctor,
   through ``PYTHONPATH``).

Downloads come from PyPI and GitHub over HTTPS. Provided AS IS.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path
from typing import Callable, List, Optional, Sequence

from .errors import BuildError, PyiDoctorError

Logger = Callable[[str], None]
SWITCHED_ENV = "PYI_DOCTOR_SWITCHED"
_VERSION_RX = re.compile(r"^3\.\d{1,2}(\.\d{1,3}((a|b|rc)\d{1,2})?)?$")


def _cache_root(cache: Optional[Path] = None) -> Path:
    from .cross.fetch import cache_dir

    return cache_dir(cache)


def parse_version(text: str) -> str:
    """``3.14``, ``3.14.6`` or ``3.16.0a2`` (``python3.14`` and ``py3.14`` are accepted too)."""
    v = str(text).strip().lower()
    for prefix in ("python", "py", "cpython-", "cp"):
        if v.startswith(prefix):
            v = v[len(prefix):].lstrip("-")
    if re.fullmatch(r"3\d{2}", v):  # 314 -> 3.14
        v = f"3.{v[1:]}"
    if not _VERSION_RX.match(v):
        raise PyiDoctorError(f"not a Python version: {text!r} (use for example 3.14, 3.14.6 or 3.16.0a2)")
    return v


def running_version() -> str:
    from .cross.fetch import running_version as rv

    return rv()


def is_running(version: str) -> bool:
    """True when this Python already is ``version`` (``3.14`` matches any 3.14.x)."""
    cur = running_version()
    minor = f"{sys.version_info.major}.{sys.version_info.minor}"
    if version.count(".") == 1:
        return version == minor
    return version == cur


def _probe(exe: str) -> Optional[str]:
    """Version (python.org style) of the interpreter ``exe``, or None when it does not run."""
    code = ("import sys;v=sys.version_info;t={'alpha':'a','beta':'b','candidate':'rc'}.get(v.releaselevel,'');"
            "print(f'{v.major}.{v.minor}.{v.micro}'+(t+str(v.serial) if t else ''));"
            "import sysconfig;print(bool(sysconfig.get_config_var('Py_GIL_DISABLED')))")
    try:
        out = subprocess.run([exe, "-c", code], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             timeout=60, text=True)
    except (OSError, subprocess.TimeoutExpired):
        return None
    lines = (out.stdout or "").split()
    if out.returncode != 0 or len(lines) < 2 or lines[1] == "True":  # skip free-threaded builds
        return None
    return lines[0]


def _matches(found: Optional[str], version: str) -> bool:
    if not found:
        return False
    if version.count(".") == 1:
        return found.startswith(version + ".") and not re.search(r"(a|b|rc)\d+$", found)
    return found == version


def _uv(cache: Optional[Path], log: Logger) -> str:
    """Path of a ``uv`` executable; installs uv from PyPI into the cache when there is none."""
    found = shutil.which("uv")
    if found:
        return found
    target = _cache_root(cache) / "tools" / "uv"
    name = "uv.exe" if os.name == "nt" else "uv"

    def located() -> Optional[Path]:
        for sub in ("bin", "Scripts"):
            if (target / sub / name).is_file():
                return target / sub / name
        return None

    if located():
        return str(located())
    log("Installing uv (to download Python versions) into the pyi-doctor cache ...")
    proc = subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                           "--upgrade", "--target", str(target), "uv"],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    exe = located()
    if proc.returncode != 0 or exe is None:
        from ._proc import tail

        raise BuildError("could not install uv from PyPI (needed to download another Python version)",
                         tail(proc.stdout or ""))
    return str(exe)


def find_python(version: str) -> Optional[str]:
    """An installed interpreter for ``version`` (no download), or None."""
    cands: List[List[str]] = []
    minor = ".".join(version.split(".")[:2])
    if os.name == "nt" and shutil.which("py"):
        try:
            out = subprocess.run(["py", f"-{minor}", "-c", "import sys;print(sys.executable)"],
                                 stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60, text=True)
            if out.returncode == 0 and out.stdout.strip():
                cands.append([out.stdout.strip()])
        except (OSError, subprocess.TimeoutExpired):
            pass
    for name in (f"python{minor}", f"python{version}"):
        exe = shutil.which(name)
        if exe:
            cands.append([exe])
    for (exe,) in cands:
        if _matches(_probe(exe), version):
            return exe
    return None


def ensure_python(version: str, *, cache: Optional[Path] = None, log: Optional[Logger] = None) -> str:
    """Interpreter for ``version``: installed one, else one installed or downloaded by uv."""
    say = log or (lambda m: None)
    version = parse_version(version)
    exe = find_python(version)
    if exe:
        return exe
    uv = _uv(cache, say)
    env = dict(os.environ)
    env.setdefault("UV_PYTHON_INSTALL_DIR", str(_cache_root(cache) / "pythons"))
    say(f"Downloading Python {version} with uv ...")
    inst = subprocess.run([uv, "python", "install", version], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace", env=env)
    found = subprocess.run([uv, "python", "find", "--no-project", version], stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, errors="replace", env=env)
    exe = (found.stdout or "").strip().splitlines()[-1:] if found.returncode == 0 else []
    if not exe or not _matches(_probe(exe[0]), version):
        from ._proc import tail

        raise BuildError(f"could not get Python {version} (uv python install {version})",
                         tail((inst.stdout or "") + (found.stdout or "")))
    return exe[0]


def app_packages(project) -> List[str]:
    """pip names of third-party packages the entry script imports (also inside ``try``)."""
    from .actions import PIP_NAMES
    from .easy import _imports

    req, opt = _imports(project)
    entry = Path(project.entry_path)
    local = {p.stem for p in entry.parent.glob("*.py*")} | {p.name for p in entry.parent.iterdir() if p.is_dir()}
    std = set(getattr(sys, "stdlib_module_names", ())) | set(sys.builtin_module_names)
    stdlib_dir = Path(sysconfig.get_paths()["stdlib"]).resolve()
    out = []
    for m in sorted(req | opt):
        if m in local or m == "__future__" or not m.isidentifier() or m in std:
            continue
        if not hasattr(sys, "stdlib_module_names"):  # Python 3.9
            import importlib.util

            try:
                spec = importlib.util.find_spec(m)
            except (ImportError, ValueError):
                spec = None
            origin = getattr(spec, "origin", None) if spec else None
            if spec and (origin in ("built-in", "frozen") or
                         (origin and stdlib_dir in Path(origin).resolve().parents
                          and "site-packages" not in Path(origin).parts)):
                continue
        out.append(PIP_NAMES.get(m, m))
    return sorted(set(out))


def _windows_only(name: str) -> bool:
    return name.lower() in {"pywin32", "wmi", "comtypes", "pygrabber", "pywinauto", "pypiwin32", "winshell"}


def prepare_env(version: str, *, packages: Sequence[str] = (), requirement_files: Sequence[Path] = (),
                cache: Optional[Path] = None, log: Optional[Logger] = None) -> str:
    """Virtual environment for ``version`` with PyInstaller and ``packages``; returns its python.

    Packages that cannot be installed for that Python are skipped with a message
    (the build's own checks then report what is missing).
    """
    say = log or (lambda m: None)
    version = parse_version(version)
    base = ensure_python(version, cache=cache, log=say)
    uv = _uv(cache, say)
    venv = _cache_root(cache) / "envs" / version
    py = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.is_file():
        say(f"Creating the build environment for Python {version}: {venv}")
        proc = subprocess.run([uv, "venv", "--seed", "--python", base, str(venv)], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors="replace")
        if proc.returncode != 0 or not py.is_file():
            from ._proc import tail

            raise BuildError(f"could not create a virtual environment for Python {version}", tail(proc.stdout or ""))

    def install(args: Sequence[str]) -> subprocess.CompletedProcess:
        # uv installs PyInstaller also on Python versions newer than its Requires-Python (prereleases).
        return subprocess.run([uv, "pip", "install", "--python", str(py), "--quiet", *args],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")

    base_pkgs = ["pyinstaller", "pefile>=2023.2.7"] + (["tomli>=1.1"] if int(version.split(".")[1]) < 11 else [])
    proc = install(base_pkgs)
    if proc.returncode != 0:
        from ._proc import tail

        raise BuildError(f"could not install PyInstaller for Python {version}", tail(proc.stdout or ""))
    for req in requirement_files:
        say(f"Installing {Path(req).name} into the Python {version} environment ...")
        proc = install(["-r", str(req)])
        if proc.returncode != 0:
            say(f"warning: {Path(req).name} could not be installed completely for Python {version}")
    wanted = [p for p in packages if not (os.name != "nt" and _windows_only(p))]
    if wanted:
        say(f"Installing the app's packages into the Python {version} environment: {', '.join(wanted)}")
        if install(wanted).returncode != 0:
            for pkg in wanted:  # one by one, so one package without a wheel does not block the rest
                if install([pkg]).returncode != 0:
                    say(f"warning: {pkg} could not be installed for Python {version}")
    return str(py)


def run_build(version: str, argv: Sequence[str], project=None, *, target: str = "native",
              requirement_files: Sequence[Path] = (), cache: Optional[Path] = None,
              log: Optional[Logger] = None, capture: bool = False):
    """Run ``pyi-doctor build <argv>`` with Python ``version``; returns its exit code.

    With ``capture`` returns ``(exit code, stdout text)`` (stderr still goes to
    this process's stderr). ``argv`` must not contain ``--python``. For a native build the app's packages
    (the entry script's imports, ``requirements`` from the config and the
    requirement files) are installed into that Python's environment; the cross
    build (``target="win"``) downloads Windows wheels itself.
    """
    say = log or (lambda m: print(m, file=sys.stderr))
    if os.environ.get(SWITCHED_ENV):
        raise PyiDoctorError("--python is not supported inside a build that was already switched")
    version = parse_version(version)
    packages: List[str] = []
    files = [Path(f) for f in requirement_files]
    if project is not None and target != "win":
        packages = list(dict.fromkeys(list(getattr(project, "requirements", []) or []) + app_packages(project)))
        req_txt = Path(project.root) / "requirements.txt"
        if req_txt.is_file() and req_txt not in files:
            files.append(req_txt)
    if target == "win":
        files = []
    py = prepare_env(version, packages=packages, requirement_files=files, cache=cache, log=say)
    env = dict(os.environ)
    pkg_root = str(Path(__file__).resolve().parent.parent)
    env["PYTHONPATH"] = pkg_root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env[SWITCHED_ENV] = version
    say(f"Building with Python {version} ({py})")
    cmd = [py, "-m", "pyi_doctor", "build", *argv]
    if capture:
        proc = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
        return proc.returncode, proc.stdout or ""
    return subprocess.call(cmd, env=env)


def strip_python_arg(argv: Sequence[str]) -> List[str]:
    """``argv`` without ``--python X`` / ``--python=X``."""
    out: List[str] = []
    skip = False
    for a in argv:
        if skip:
            skip = False
            continue
        if a == "--python":
            skip = True
            continue
        if a.startswith("--python="):
            continue
        out.append(a)
    return out


# --------------------------------------------------------------------------- automatic switch
NO_SWITCH_ENV = "PYI_DOCTOR_NO_PYTHON_SWITCH"
FALLBACK_ENV = "PYI_DOCTOR_FALLBACK_PYTHON"
DEFAULT_FALLBACK = "3.14"  # newest-but-one minor: PyInstaller supports it and most packages ship wheels for it
_REPORT_MARK = "\x1epyi-doctor-report "


def newest_supported() -> tuple:
    """Newest ``(major, minor)`` the installed PyInstaller declares support for (``Requires-Python <3.16`` -> 3.15)."""
    try:
        from importlib.metadata import metadata

        spec = metadata("pyinstaller").get("Requires-Python") or ""
        m = re.search(r"<\s*3\.(\d+)", spec)
        if m:
            return (3, int(m.group(1)) - 1)
    except Exception:  # noqa: BLE001 - not installed or no metadata
        pass
    return (3, 15)


def auto_version() -> Optional[str]:
    """Python version to build with instead of this one, or None.

    When this Python is newer than every PyInstaller release (3.16 and later, prereleases included), builds
    switch to :data:`DEFAULT_FALLBACK` (``PYI_DOCTOR_FALLBACK_PYTHON`` sets another). ``PYI_DOCTOR_NO_PYTHON_SWITCH=1``
    or ``build --no-python-switch`` keeps this Python.
    """
    if os.environ.get(SWITCHED_ENV) or os.environ.get(NO_SWITCH_ENV, "").strip() not in ("", "0"):
        return None
    if sys.version_info[:2] <= newest_supported():
        return None
    version = parse_version(os.environ.get(FALLBACK_ENV) or DEFAULT_FALLBACK)
    return None if is_running(version) else version


def switch_note(version: str) -> str:
    return (f"Python {running_version()} is newer than every PyInstaller release; building with Python {version} "
            f"instead (the exe contains Python {version}). Keep this Python: --no-python-switch")


def build_all_with(version: str, project, kwargs: dict, *, cache: Optional[Path] = None,
                   log: Optional[Logger] = None):
    """:func:`pyi_doctor.pipeline.build_all` run by Python ``version``; returns the :class:`~pyi_doctor.report.Report`."""
    import dataclasses
    import json

    from .report import Report

    say = log or (lambda m: None)
    target = kwargs.get("target") or "native"
    packages: List[str] = []
    files: List[Path] = []
    if target != "win":
        packages = list(dict.fromkeys(list(project.requirements or []) + app_packages(project)))
        req_txt = Path(project.root) / "requirements.txt"
        if req_txt.is_file():
            files.append(req_txt)
    py = prepare_env(version, packages=packages, requirement_files=files, cache=cache, log=say)
    data = {f.name: getattr(project, f.name) for f in dataclasses.fields(project)}
    kw = {k: v for k, v in kwargs.items() if k not in ("log", "switch_python")}
    if kw.get("sign") is not None:
        kw["sign"] = dataclasses.asdict(kw["sign"])
    payload = json.dumps({"project": data, "kwargs": kw}, default=str)
    env = dict(os.environ)
    pkg_root = str(Path(__file__).resolve().parent.parent)
    env["PYTHONPATH"] = pkg_root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env[SWITCHED_ENV] = version
    env["PYTHONIOENCODING"] = "utf-8"
    say(f"Building with Python {version} ({py})")
    proc = subprocess.Popen([py, "-m", "pyi_doctor.pyswitch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    assert proc.stdin is not None and proc.stdout is not None
    proc.stdin.write(payload)
    proc.stdin.close()
    report = None
    tail_lines: List[str] = []
    for line in proc.stdout:
        line = line.rstrip("\n")
        if line.startswith(_REPORT_MARK):
            try:
                report = Report.from_dict(json.loads(line[len(_REPORT_MARK):]))
            except (ValueError, TypeError):
                report = None
            continue
        tail_lines = (tail_lines + [line])[-20:]
        say(line)
    proc.wait()
    if report is None:
        raise BuildError(f"build with Python {version} failed (exit code {proc.returncode})", "\n".join(tail_lines))
    return report


def _child_main() -> int:
    """Child side of :func:`build_all_with`: read the job from stdin, print the log, then the report."""
    import json

    from .config import Project
    from .pipeline import build_all

    job = json.loads(sys.stdin.read())
    pdata = dict(job["project"])
    detected = pdata.pop("detected", None)
    project = Project.from_dict(pdata, root=pdata.get("root", "."))
    if detected:
        project.detected = list(detected)
    kw = dict(job["kwargs"])
    if kw.get("sign"):
        from .signing import SignConfig

        kw["sign"] = SignConfig(**kw["sign"])
    report = build_all(project, log=lambda m: print(m, flush=True), switch_python=False, **kw)
    print(_REPORT_MARK + json.dumps(report.to_dict(), default=str, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(_child_main())
