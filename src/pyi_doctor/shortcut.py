"""Desktop shortcut for the window: ``pyi-doctor shortcut``.

- Windows: ``pyi-doctor.lnk`` on the desktop, pointing to ``pyi-doctor-gui.exe``
  (no console window). Created through the Windows Script Host COM object.
- Linux: ``pyi-doctor.desktop`` in ``~/.local/share/applications`` (app menu)
  and, when the folder exists, on the desktop.
- macOS: ``pyi-doctor.command`` on the desktop (opens through Terminal).

Only files for the current user are written; nothing needs administrator rights.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path
from typing import List, Optional

from .errors import PyiDoctorError

NAME = "pyi-doctor"


def gui_command() -> List[str]:
    """Command that opens the window with this Python installation."""
    exe = "pyi-doctor-gui.exe" if sys.platform == "win32" else "pyi-doctor-gui"
    for folder in (sysconfig.get_path("scripts"), str(Path(sys.executable).parent)):
        cand = Path(folder) / exe
        if cand.is_file():
            return [str(cand)]
    found = shutil.which("pyi-doctor-gui")
    if found:
        return [found]
    py = sys.executable
    if sys.platform == "win32":
        pyw = Path(py).with_name("pythonw.exe")
        if pyw.is_file():
            py = str(pyw)
    return [py, "-m", "pyi_doctor.gui"]


def windows_desktop() -> Path:
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", "[Environment]::GetFolderPath('Desktop')"],
                             capture_output=True, text=True, timeout=30).stdout.strip()
        if out:
            return Path(out)
    except (OSError, subprocess.SubprocessError):
        pass
    return Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Desktop"


def _ps_quote(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def windows_script(lnk: Path, cmd: List[str]) -> str:
    """PowerShell that writes the .lnk file."""
    target, args = cmd[0], " ".join(f'"{a}"' if " " in a else a for a in cmd[1:])
    return ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut(" + _ps_quote(str(lnk)) + ");"
            f"$s.TargetPath={_ps_quote(target)};$s.Arguments={_ps_quote(args)};"
            f"$s.WorkingDirectory={_ps_quote(str(Path.home()))};"
            f"$s.Description={_ps_quote('pyi-doctor: build Python apps as Windows programs')};$s.Save()")


def desktop_entry(cmd: List[str]) -> str:
    exec_line = " ".join(f'"{c}"' if " " in c else c for c in cmd)
    return ("[Desktop Entry]\nType=Application\nName=pyi-doctor\n"
            "Comment=Build Python apps as programs\n"
            f"Exec={exec_line}\nTerminal=false\nCategories=Development;\n")


def mac_command(cmd: List[str]) -> str:
    import shlex

    return "#!/bin/sh\n" + " ".join(shlex.quote(c) for c in cmd) + " &\n"


def create(desktop: Optional[Path] = None, *, platform: str = sys.platform) -> List[Path]:
    """Create the shortcut(s); returns the written paths."""
    cmd = gui_command()
    written: List[Path] = []
    if platform == "win32":
        desk = desktop or windows_desktop()
        desk.mkdir(parents=True, exist_ok=True)
        lnk = desk / f"{NAME}.lnk"
        proc = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", windows_script(lnk, cmd)],
                              capture_output=True, text=True, timeout=60)
        if proc.returncode != 0 or not lnk.is_file():
            raise PyiDoctorError(f"could not create the shortcut: {(proc.stderr or proc.stdout).strip()[:300]}")
        return [lnk]
    if platform == "darwin":
        desk = desktop or Path.home() / "Desktop"
        desk.mkdir(parents=True, exist_ok=True)
        f = desk / f"{NAME}.command"
        f.write_text(mac_command(cmd), encoding="utf-8")
        f.chmod(0o755)
        return [f]
    apps = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / "applications"
    apps.mkdir(parents=True, exist_ok=True)
    entry = desktop_entry(cmd)
    f = apps / f"{NAME}.desktop"
    f.write_text(entry, encoding="utf-8")
    f.chmod(0o755)
    written.append(f)
    desk = desktop or Path.home() / "Desktop"
    if desk.is_dir():
        d = desk / f"{NAME}.desktop"
        d.write_text(entry, encoding="utf-8")
        d.chmod(0o755)
        written.append(d)
    return written


def can_open_window() -> bool:
    """Whether a window can probably be shown (display present, tkinter importable)."""
    if sys.platform not in ("win32", "darwin") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")):
        return False
    try:
        import tkinter  # noqa: F401
    except ImportError:
        return False
    return True
