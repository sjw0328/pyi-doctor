"""Smoke test: start the built executable away from the build machine's Python.

The build output is copied to a temporary folder and started with a reduced
environment (no PYTHONPATH/PYTHONHOME/virtualenv, Python folders removed from
PATH). This catches many "works on my PC only" problems such as missing hidden
imports or data files. It is a heuristic and does not reproduce a clean PC.

Outcome rules:

* exits with code 0 (or the expected code)       -> passed
* still running when the timeout elapses           -> passed ("alive"; e.g. GUI apps)
* exits with another code, or (Windows) an error
  dialog from the PyInstaller bootloader is shown  -> failed

On Windows the app is started minimized without taking the focus (``minimized``), so the test does not
look like a window that opens and crashes; a still-running app is closed by the test on purpose.
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence

_PATTERNS = [
    (re.compile(r"ModuleNotFoundError: No module named '([^']+)'"), "module"),
    (re.compile(r"ImportError: No module named '?([\w.]+)'?"), "module"),
    (re.compile(r"ImportError: cannot import name '?([\w.]+)'?"), "symbol"),
    (re.compile(r"(?:DLL load failed[^\n]*|Failed to load Python DLL[^\n]*|Error loading Python lib[^\n]*)"), "dll"),
    (re.compile(r"FileNotFoundError: [^\n]*?'([^']+)'"), "file"),
]
_FAIL_MARKERS = ("Traceback (most recent call last)", "[PYI-", "Failed to execute script", "Unhandled exception in script")
_ERROR_WINDOW_TITLES = ("Unhandled exception in script", "Failed to execute script", "Fatal error detected")
# Text inside a message box (any title) that means the app could not start, e.g. Qt's fatal error box
# ("This application failed to start because no Qt platform plugin could be initialized.").
_ERROR_DIALOG_TEXTS = (
    "failed to start because",
    "qt platform plugin",
    "unhandled exception",
    "failed to execute script",
    "traceback (most recent call last)",
    "the code execution cannot proceed",
    "is not a valid win32 application",
)


@dataclass
class SmokeResult:
    ok: bool
    status: str  # "passed-exit" | "passed-alive" | "failed" | "error"
    exit_code: Optional[int]
    duration: float
    missing_modules: List[str] = field(default_factory=list)
    missing_files: List[str] = field(default_factory=list)
    dll_errors: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    output_tail: str = ""
    message: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def analyze_output(text: str) -> Dict[str, List[str]]:
    """Extract missing modules, files and DLL errors from program output."""
    found: Dict[str, List[str]] = {"module": [], "symbol": [], "dll": [], "file": []}
    for rx, kind in _PATTERNS:
        for m in rx.finditer(text):
            val = m.group(1) if m.groups() else m.group(0)
            val = val.strip()
            if kind == "file":
                val = val.replace("\\\\", "\\")  # repr() doubles Windows backslashes
            if val and val not in found[kind]:
                found[kind].append(val)
    return found


def suggestions_for(found: Dict[str, List[str]]) -> List[str]:
    tips: List[str] = []
    for mod in found["module"]:
        tips.append(f"add '{mod}' to hidden_imports (or check that the package is installed in the build environment)")
    for f in found["file"]:
        tips.append(f"file '{f}' was not found at runtime; bundle it with add_data and load it relative to sys._MEIPASS")
    if found["dll"]:
        tips.append("a DLL failed to load; check that the Visual C++ runtime and native dependencies are bundled")
    return tips


def clean_env(base: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Environment without the build machine's Python settings."""
    env = dict(os.environ if base is None else base)
    for key in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONUSERBASE", "VIRTUAL_ENV", "CONDA_PREFIX", "PYTHONSAFEPATH"):
        env.pop(key, None)
    prefixes = {os.path.normcase(os.path.abspath(p)) for p in {sys.prefix, sys.base_prefix, sys.exec_prefix} if p}
    path_parts = env.get("PATH", "").split(os.pathsep)
    kept = []
    for part in path_parts:
        norm = os.path.normcase(os.path.abspath(part)) if part else ""
        if norm and any(norm == p or norm.startswith(p + os.sep) for p in prefixes):
            continue
        kept.append(part)
    env["PATH"] = os.pathsep.join(kept)
    return env


def _stage(exe: Path, dest_root: Path) -> Path:
    """Copy the executable (and its onedir folder) into ``dest_root``."""
    folder = exe.parent
    if (folder / "_internal").is_dir():
        target = dest_root / folder.name
        shutil.copytree(folder, target)
        return target / exe.name
    target = dest_root / exe.name
    shutil.copy2(exe, target)
    return target


def _kill_tree(proc: subprocess.Popen) -> None:
    if proc.poll() is not None:
        return
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=30)
        else:
            os.killpg(proc.pid, signal.SIGKILL)
    except Exception:
        proc.kill()
    try:
        proc.wait(timeout=10)
    except Exception:  # pragma: no cover
        pass


def run_command(
    cmd: Sequence[str],
    *,
    cwd: Path,
    timeout: float,
    env: Optional[Dict[str, str]] = None,
    expect_exit_code: Optional[int] = None,
    minimized: bool = True,
) -> SmokeResult:
    """Run ``cmd`` and classify the outcome (used by :func:`run`; testable directly)."""
    start = time.monotonic()
    kwargs: dict = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        if minimized:
            kwargs["startupinfo"] = _minimized_startupinfo()
    else:
        kwargs["start_new_session"] = True
    out_file = tempfile.TemporaryFile()
    try:
        proc = subprocess.Popen(
            list(cmd), cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=out_file, stderr=subprocess.STDOUT, **kwargs
        )
    except OSError as exc:
        out_file.close()
        return SmokeResult(False, "error", None, 0.0, message=f"could not start: {exc}")

    alive = False
    error_window = ""
    deadline = start + timeout
    while True:
        code = proc.poll()
        if code is not None:
            break
        if sys.platform == "win32":
            error_window = _find_error_window(proc.pid)
            if error_window:
                break
        if time.monotonic() >= deadline:
            alive = True
            break
        time.sleep(0.2)
    if alive or error_window:
        _kill_tree(proc)
    duration = round(time.monotonic() - start, 2)
    out_file.seek(0)
    text = out_file.read().decode("utf-8", "replace")
    out_file.close()

    found = analyze_output(text)
    res = SmokeResult(
        ok=False,
        status="failed",
        exit_code=None if (alive or error_window) else proc.returncode,
        duration=duration,
        missing_modules=found["module"],
        missing_files=found["file"],
        dll_errors=found["dll"],
        suggestions=suggestions_for(found),
        output_tail="\n".join(text.splitlines()[-30:]),
    )
    if res.dll_errors and _under_wine():
        res.suggestions.append("running under Wine: Wine lacks some Windows system DLLs and APIs (for example "
                               "icuuc.dll, which Qt 6 needs); confirm a DLL error on real Windows")
    if "calendar.py" in text and "Invalid format string" in text and _under_wine():
        res.suggestions.append("running under Wine: Python 3.15+ 'calendar' (also imported by http.cookiejar, "
                               "requests, ...) fails under Wine because Wine's C runtime rejects the '%OB' date "
                               "format; confirm on real Windows")
    if error_window:
        res.message = f"error dialog shown: {error_window!r}"
    elif alive:
        crashed_text = any(m in text for m in _FAIL_MARKERS)
        res.ok = not crashed_text
        res.status = "passed-alive" if res.ok else "failed"
        res.message = (
            f"still running after {timeout:g}s (treated as started)"
            if res.ok
            else f"still running after {timeout:g}s but printed an error"
        )
    else:
        want = 0 if expect_exit_code is None else expect_exit_code
        res.ok = res.exit_code == want
        res.status = "passed-exit" if res.ok else "failed"
        res.message = f"exited with code {res.exit_code}" + ("" if res.ok else f" (expected {want})")
    return res


def run(
    exe: Path,
    *,
    args: Sequence[str] = (),
    timeout: float = 15.0,
    isolate: bool = True,
    expect_exit_code: Optional[int] = None,
    minimized: bool = True,
) -> SmokeResult:
    """Copy ``exe`` to a temp folder and start it with a reduced environment.

    ``minimized`` (Windows): the app's first window (and a console app's console) starts minimized and does
    not take the focus. Apps that pick their own window state may still show.
    """
    exe = Path(exe)
    if not exe.is_file():
        return SmokeResult(False, "error", None, 0.0, message=f"{exe} not found")
    if not isolate:
        return run_command([str(exe), *args], cwd=exe.parent, timeout=timeout, expect_exit_code=expect_exit_code,
                           minimized=minimized)
    _clean_old_dirs()
    tmp = Path(tempfile.mkdtemp(prefix="pyi-doctor-smoke-"))
    try:
        try:
            staged = _stage(exe, tmp)
        except OSError as exc:  # antivirus holding the new exe, disk full, ...
            return SmokeResult(False, "error", None, 0.0, message=f"could not copy the exe for the start test: {exc}")
        return run_command(
            [str(staged), *args], cwd=tmp, timeout=timeout, env=clean_env(), expect_exit_code=expect_exit_code,
            minimized=minimized,
        )
    finally:
        _cleanup(tmp)


def _cleanup(tmp: Path) -> None:
    """Delete the temp copy; close anything still running from it first. Never raises.

    On Windows the app (or a child it started, or an antivirus scan) can hold the exe for a while after the
    test (``WinError 5`` / ``32``). What cannot be deleted now is left and removed by a later run.
    """
    from .portable import remove_path, stop_running_from

    try:
        if remove_path(tmp, tries=3, delay=0.3):
            return
        stop_running_from(tmp)
        remove_path(tmp, tries=6, delay=0.5)
    except Exception:  # noqa: BLE001 - cleanup only
        pass


def _clean_old_dirs(max_age: float = 3600.0) -> None:
    """Remove ``pyi-doctor-smoke-*`` folders left by earlier runs (older than ``max_age`` seconds)."""
    from .portable import remove_path

    try:
        now = time.time()
        for d in Path(tempfile.gettempdir()).glob("pyi-doctor-smoke-*"):
            try:
                if d.is_dir() and now - d.stat().st_mtime > max_age:
                    remove_path(d, tries=1)
            except OSError:
                pass
    except OSError:
        pass


# ---------------------------------------------------------------- Windows only
SW_SHOWMINNOACTIVE = 7


def _minimized_startupinfo():  # pragma: no cover - Windows only
    """STARTUPINFO asking Windows to show the first window minimized, without activating it."""
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = SW_SHOWMINNOACTIVE
    return si


def _find_error_window(root_pid: int) -> str:  # pragma: no cover - Windows only
    """Return the title (or text) of an error dialog owned by the process tree.

    Matches PyInstaller bootloader dialogs by title and other message boxes (class ``#32770``) by their text,
    so a fatal error box that keeps the process alive is not taken for a running app.
    """
    try:
        import ctypes
        from ctypes import wintypes

        pids = _process_tree(root_pid)
        user32 = ctypes.windll.user32
        found: List[str] = []

        def _text(hwnd) -> str:
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            return buf.value

        def _class(hwnd) -> str:
            buf = ctypes.create_unicode_buffer(64)
            user32.GetClassNameW(hwnd, buf, 64)
            return buf.value

        enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        @enum_proc
        def _enum(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value not in pids:
                return True
            title = _text(hwnd)
            if any(m.lower() in title.lower() for m in _ERROR_WINDOW_TITLES):
                found.append(title)
                return False
            if _class(hwnd) == "#32770":
                texts: List[str] = []

                @enum_proc
                def _child(ch, _lp):
                    texts.append(_text(ch))
                    return True

                user32.EnumChildWindows(hwnd, _child, 0)
                body = " ".join(t for t in texts if t)
                if any(m in body.lower() for m in _ERROR_DIALOG_TEXTS):
                    found.append(f"{title}: {body}".strip(": ")[:200])
                    return False
            return True

        user32.EnumWindows(_enum, 0)
        return found[0] if found else ""
    except Exception:
        return ""


def _under_wine() -> bool:
    """True when this Python runs under Wine (Windows Python on Linux/macOS)."""
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        return hasattr(ctypes.windll.ntdll, "wine_get_version")
    except Exception:  # noqa: BLE001
        return False


def _process_tree(root_pid: int) -> set:  # pragma: no cover - Windows only
    import ctypes
    from ctypes import wintypes

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_void_p),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", ctypes.c_wchar * 260),
        ]

    k32 = ctypes.windll.kernel32
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k32.CreateToolhelp32Snapshot(0x00000002, 0)  # TH32CS_SNAPPROCESS
    parents = {}
    try:
        entry = PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
        ok = k32.Process32FirstW(snap, ctypes.byref(entry))
        while ok:
            parents.setdefault(entry.th32ParentProcessID, []).append(entry.th32ProcessID)
            ok = k32.Process32NextW(snap, ctypes.byref(entry))
    finally:
        k32.CloseHandle(snap)
    tree, stack = {root_pid}, [root_pid]
    while stack:
        for child in parents.get(stack.pop(), []):
            if child not in tree:
                tree.add(child)
                stack.append(child)
    return tree
