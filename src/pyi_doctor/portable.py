"""Portable builds with PyInstaller.

* onedir (default): ``dist/portable/<name>/<name>.exe`` plus its ``_internal``
  folder. This layout is generally reported to trigger fewer antivirus
  heuristics than onefile, and it is what the installer packages.
* onefile (optional): ``dist/onefile/<name>.exe``.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

from ._proc import run_logged
from .config import Project
from .errors import BuildError, ToolNotFoundError
from .versioninfo import write_version_file


@dataclass
class Artifact:
    """A file produced by a build step."""

    kind: str  # "onedir", "onefile", "installer", "zip", ...
    path: Path  # the executable (or archive) itself
    folder: Optional[Path] = None  # onedir folder, if any
    work: Optional[Path] = None  # PyInstaller work folder actually used (TOC files for license collection)
    collected: Optional[List[str]] = None  # packages added with --collect-all automatically (see natives)

    def to_dict(self) -> dict:
        return {"kind": self.kind, "path": str(self.path), "folder": str(self.folder) if self.folder else None}


def pyinstaller_available() -> bool:
    # Presence check only: PyInstaller is run as a separate process and its
    # code is never imported into pyi-doctor.
    import importlib.util

    if importlib.util.find_spec("PyInstaller") is not None:
        return True
    from ._env import refresh

    refresh()  # installed after this process started (pip's per-user folder, for example)
    return importlib.util.find_spec("PyInstaller") is not None


def pyinstaller_version() -> Optional[str]:
    try:
        from importlib.metadata import version

        return version("pyinstaller")
    except Exception:
        return None


# Runtime hook added to every build: a child process started by ``multiprocessing`` (also used inside
# libraries) runs the exe again with ``--multiprocessing-fork``. Without ``freeze_support()`` in the app,
# that child starts the whole app again: windows that close and reopen, or open without end.
FREEZE_SUPPORT_HOOK = """\
# added by pyi-doctor: a multiprocessing child must not start a second copy of the app.
# As in Python's own spawn children, the app script runs as __mp_main__ (its functions are defined,
# the `if __name__ == "__main__":` part is skipped); when the script's top level has run, the child's
# work runs and the process exits.
import sys
if len(sys.argv) >= 2 and sys.argv[1] == "--multiprocessing-fork":
    import os
    import multiprocessing
    import multiprocessing.process
    import multiprocessing.spawn

    multiprocessing.process.ORIGINAL_DIR = None
    _pyi_doctor_script = {script!r}
    _pyi_doctor_is_forking = multiprocessing.spawn.is_forking
    # freeze_support() called by the app while its script is still running (top level, before its
    # functions exist) does nothing; the child's work runs once the whole top level has run
    multiprocessing.spawn.is_forking = lambda argv: False

    def _pyi_doctor_profile(frame, event, arg):
        if (event != "return" or frame.f_back is not None or frame.f_code.co_name != "<module>"
                or os.path.basename(frame.f_code.co_filename) != _pyi_doctor_script):
            return
        sys.setprofile(None)
        multiprocessing.spawn.is_forking = _pyi_doctor_is_forking
        multiprocessing.freeze_support()  # runs the child's work and exits

    __name__ = "__mp_main__"
    __file__ = os.path.normpath(os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(sys.executable)),
                                             _pyi_doctor_script))
    sys.setprofile(_pyi_doctor_profile)
elif "-c" in sys.argv[1:]:
    # multiprocessing helper processes (resource tracker, fork server): run only their code
    _pyi_doctor_i = sys.argv.index("-c")
    if _pyi_doctor_i + 1 < len(sys.argv) and sys.argv[_pyi_doctor_i + 1].startswith((
            "from multiprocessing.resource_tracker import main",
            "from multiprocessing.forkserver import main",
            "import sys; from multiprocessing.forkserver import main")):
        exec(sys.argv[_pyi_doctor_i + 1])
        sys.exit()
"""


def write_runtime_hook(work: Path, script: str = "main.py") -> Path:
    """Write :data:`FREEZE_SUPPORT_HOOK` for the entry script named ``script`` into ``work``; returns its path."""
    path = Path(work) / "pyi_doctor_rth_freeze_support.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(FREEZE_SUPPORT_HOOK.format(script=script), encoding="utf-8")
    return path


def auto_collect(project: Project) -> List[str]:
    """Packages the app imports that load native libraries PyInstaller has no hook for (see :mod:`.natives`)."""
    from .autodetect import app_imports
    from .natives import auto_collect as _auto

    try:
        mods = app_imports(project.entry_path) if project.entry_path.is_file() else set()
        return _auto(mods, skip=list(project.collect_all) + list(project.excludes))
    except Exception:  # noqa: BLE001 - a guess; never stop the build over it
        return []


def build_command(project: Project, *, onefile: bool, version_file: Optional[Path] = None,
                  work: Optional[Path] = None, runtime_hook: Optional[Path] = None,
                  collect: Optional[List[str]] = None) -> List[str]:
    """Return the PyInstaller command line for one build mode (``work``: PyInstaller work folder)."""
    mode = "onefile" if onefile else "onedir"
    dist = project.output_path / ("onefile" if onefile else "portable")
    work = work or project.work_path / mode
    cmd: List[str] = [
        sys.executable,
        "-m",
        "PyInstaller",
        str(project.entry_path),
        "--noconfirm",
        "--clean",
        "--log-level",
        "WARN",
        "--name",
        project.name,
        "--distpath",
        str(dist),
        "--workpath",
        str(work),
        "--specpath",
        str(work),
        "--onefile" if onefile else "--onedir",
        "--console" if project.console else "--windowed",
    ]
    if not project.upx:
        cmd.append("--noupx")
    if project.icon_path:
        cmd += ["--icon", str(project.icon_path)]
    if version_file is not None:
        cmd += ["--version-file", str(version_file)]
    if runtime_hook is not None:
        cmd += ["--runtime-hook", str(runtime_hook)]
    for mod in project.hidden_imports:
        cmd += ["--hidden-import", mod]
    for mod in project.excludes:
        cmd += ["--exclude-module", mod]
    for pkg in dict.fromkeys(list(project.collect_all) + list(collect or [])):
        cmd += ["--collect-all", pkg]
    for src, dest in project.add_data:
        cmd += ["--add-data", f"{project.resolve(src)}{os.pathsep}{dest}"]
    cmd += list(project.pyinstaller_args)
    return cmd


def expected_exe(project: Project, *, onefile: bool) -> Path:
    if onefile:
        return project.output_path / "onefile" / project.exe_name
    return project.output_path / "portable" / project.name / project.exe_name


# "file is used by another process" / "access is denied" while PyInstaller rewrites its files:
# usually an antivirus scan, OneDrive sync, an Explorer window or the previous exe still running.
_LOCKED = re.compile(r"WinError (32|5)\b|being used by another process|Access is denied|"
                     r"다른 프로세스가 파일을 사용|액세스가 거부|file in it is in use", re.I)
LOCK_RETRIES = 3


def is_lock_error(text: str) -> bool:
    """``text`` (PyInstaller output or an error message) reports a locked or busy file."""
    return bool(_LOCKED.search(text or ""))


def stop_running_from(folder: Path) -> int:
    """Windows: end processes whose exe is inside ``folder`` (a previous build still open). Returns the count."""
    if sys.platform != "win32":
        return 0
    folder_s = str(Path(folder).resolve()).rstrip("\\") + "\\"
    script = ("$n=0; Get-Process | Where-Object { $_.Path -and $_.Path.StartsWith($env:PYI_DOCTOR_KILL_DIR, "
              "[StringComparison]::OrdinalIgnoreCase) } | ForEach-Object { Stop-Process -Id $_.Id -Force; $n++ }; $n")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                             env={**os.environ, "PYI_DOCTOR_KILL_DIR": folder_s}, capture_output=True,
                             text=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        n = int((out.stdout or "0").strip().splitlines()[-1] or 0)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return 0
    if n:
        time.sleep(1.0)
    return n


def remove_path(path: Path, *, tries: int = 6, delay: float = 0.5) -> bool:
    """Delete a file or folder, retrying while something holds it; read-only files are made writable.

    Returns False when it still exists after ``tries`` attempts.
    """
    path = Path(path)

    def _writable(func, p, _exc):
        try:
            os.chmod(p, 0o700)
            func(p)
        except OSError:
            pass

    for i in range(tries):
        if not path.exists() and not path.is_symlink():
            return True
        try:
            if path.is_dir() and not path.is_symlink():
                shutil.rmtree(path, onerror=_writable)
            else:
                path.unlink()
        except OSError:
            pass
        if not path.exists():
            return True
        time.sleep(delay * (i + 1))
    return not path.exists()


def _clear_target(target: Path) -> None:
    if not target.exists():
        return
    if remove_path(target, tries=3):
        return
    # the app from the previous build is probably still running
    stop_running_from(target if target.is_dir() else target.parent)
    if not remove_path(target, tries=6):
        raise BuildError(
            f"could not delete the previous build {target}: a file in it is in use. "
            "Close the program built before and any window showing that folder, then build again")


def _fresh_work(base: Path, mode: str) -> Path:
    """``base/mode`` if it can be emptied, otherwise a new ``base/mode-N`` (the old one stays locked)."""
    work = base / mode
    if remove_path(work, tries=4):
        return work
    for n in range(2, 50):
        alt = base / f"{mode}-{n}"
        if remove_path(alt, tries=1):
            return alt
    return base / f"{mode}-{int(time.time())}"


def build(project: Project, *, onefile: bool = False, timeout: Optional[float] = 3600) -> Artifact:
    """Run PyInstaller and return the produced artifact.

    Locked files are handled: the previous build is deleted with retries (a copy of the app still running
    from it is closed on Windows) and when PyInstaller fails because a file is in use (``WinError 32``,
    typical for antivirus scans and OneDrive), it is run again in a fresh work folder, up to
    :data:`LOCK_RETRIES` more times.
    """
    if not pyinstaller_available():
        from ._env import ensure_pyinstaller

        problem = ensure_pyinstaller(print)
        if problem:
            raise ToolNotFoundError(problem)
    project.check_files()
    mode = "onefile" if onefile else "onedir"
    base = project.work_path
    exe = expected_exe(project, onefile=onefile)
    target = exe if onefile else exe.parent
    _clear_target(target)  # PyInstaller --noconfirm also removes it; do it first for clear errors
    collect = auto_collect(project)
    retried: List[str] = []
    for attempt in range(LOCK_RETRIES + 1):
        work = _fresh_work(base, mode)
        version_file = None
        if sys.platform == "win32":
            version_file = write_version_file(project, work / "version_info.txt")
        hook = write_runtime_hook(work, project.entry_path.stem + ".py")
        cmd = build_command(project, onefile=onefile, version_file=version_file, work=work, runtime_hook=hook,
                            collect=collect)
        log = work / "pyinstaller.log"
        try:
            run_logged(cmd, cwd=Path(project.root), log_path=log, what=f"PyInstaller ({mode})", timeout=timeout)
        except BuildError as exc:
            text = f"{exc} {getattr(exc, 'log_tail', '')}"
            if attempt >= LOCK_RETRIES or not is_lock_error(text):
                if retried:
                    exc.args = (f"{exc.args[0]} (after {len(retried)} retries for files in use)",) + exc.args[1:]
                raise
            retried.append(str(work))
            stop_running_from(target if target.is_dir() else target.parent)
            remove_path(target, tries=2)
            time.sleep(1.5 * (attempt + 1))  # give the antivirus / sync client time to let go
            continue
        break
    if not exe.is_file():
        raise BuildError(f"PyInstaller finished but {exe} was not created", log_path=str(log))
    if retried:
        try:
            with open(log, "a", encoding="utf-8") as fh:
                fh.write(f"\n[pyi-doctor] built after {len(retried)} retries for files in use: {', '.join(retried)}\n")
        except OSError:
            pass
        for old in retried:
            if Path(old) != work:
                remove_path(Path(old), tries=1)
    return Artifact(kind=mode, path=exe, folder=None if onefile else exe.parent, work=work, collected=collect)
