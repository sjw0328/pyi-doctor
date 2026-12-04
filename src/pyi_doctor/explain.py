"""Short explanations of the keys pyi-doctor prints (``pyi-doctor explain KEY``).

Keys: antivirus risk factors (``diagnose``), action kinds (``build --json``),
check names (``check``) and ``exit-codes``. Meant for people and AI agents
that see a key and need its meaning without reading the README.
"""

from __future__ import annotations

from typing import List, Optional

from .actions import KINDS

FACTOR_DETAIL = {
    "upx": "UPX compresses the exe; packed executables are a frequent heuristic trigger.",
    "onefile": "A onefile exe unpacks itself to a temp folder at every start, which resembles droppers.",
    "no_version_info": "No Windows version resource (company, product, version) in the exe.",
    "unsigned": "No Authenticode signature. A certificate from a trusted authority usually helps most.",
    "stock_bootloader": "The exe's code section matches a prebuilt PyInstaller bootloader shared by many unrelated "
                        "files, including malware built with PyInstaller.",
    "wx_section": "A PE section is both writable and executable, which is typical of packers and patched files.",
    "sensitive_modules": "The bundle contains modules (keyboard hooks, browser cookie access, screen capture, ...) "
                         "that are also common in malicious Python tools. 'pyi-doctor inspect' lists them.",
    "default_icon": "The exe uses PyInstaller's default icon.",
}

CHECK_DETAIL = {
    "python": "Python bitness and version used for the build.",
    "pyinstaller": "PyInstaller must be installed in the Python that runs pyi-doctor.",
    "venv": "Building in a virtual environment keeps unrelated packages out of the bundle.",
    "installer": "Inno Setup for the setup.exe (Windows); downloaded automatically when missing.",
    "defender": "Microsoft Defender command-line scanner (Windows) for the optional scan.",
    "gh": "GitHub CLI, needed only for --github-release.",
    "guessed": "A setting guessed from the project folder; save with 'pyi-doctor init --write'.",
    "entry": "The entry script must exist and compile.",
    "icon": "A valid .ico with a 256x256 image; no icon adds the default_icon factor.",
    "app_id": "Fixed installer AppId so new versions upgrade the old install.",
    "publisher": "Company name shown in the installer and file properties.",
    "license_file": "File shown on the installer's license page.",
    "add_data": "Each add_data source must exist.",
    "upx": "upx = true adds the highest-weight risk factor.",
    "onefile": "onefile adds a risk factor; the onedir build is always made too.",
    "cross": "Limits of --target win (no tkinter, wheels only, ...).",
    "config": "Whether the settings could be loaded.",
    "imports": "Packages the entry script imports that the build Python does not have.",
    "relaunch": "The script starts sys.executable; in the exe that is the exe itself, so the app opens again. "
                "Guard it with: if not getattr(sys, 'frozen', False).",
    "folder": "The project folder should be the app's own folder, not the desktop or downloads folder.",
}

EXIT_CODES = """\
exit codes
  0  success (build: no step failed; check: nothing would stop the build)
  1  failed (a build step or the start test failed, a check would stop the build, or an error)
  2  bad arguments or a file given on the command line was not found"""


def topics() -> List[str]:
    from .antivirus import LABELS, WEIGHTS

    out = ["risk factors (diagnose):"]
    out += [f"  {k:<18} +{WEIGHTS[k]:<3} {LABELS[k]}" for k in WEIGHTS]
    out.append("actions (build --json 'actions[].kind'):")
    out += [f"  {k:<24} {v}" for k, v in KINDS.items()]
    out.append("checks (check):")
    out += [f"  {k:<14} {v}" for k, v in CHECK_DETAIL.items()]
    out.append("other: exit-codes")
    return out


def explain(key: str) -> Optional[str]:
    from .antivirus import ADVICE, LABELS, WEIGHTS

    k = key.strip().lower().replace("-", "_")
    if k in ("exit_codes", "exit_code", "exit"):
        return EXIT_CODES
    if k in WEIGHTS:
        return (f"{k} (risk factor, +{WEIGHTS[k]}): {LABELS[k]}\n  why: {FACTOR_DETAIL.get(k, '')}\n"
                f"  what to do: {ADVICE[k]}\n  The score compares your own builds; it does not predict any "
                f"antivirus verdict.")
    if k in KINDS:
        auto = " Applied automatically by 'build --fix'." if k in ("add_hidden_import", "add_data") else ""
        return f"{k} (action): {KINDS[k]}.{auto}"
    if k in CHECK_DETAIL:
        return f"{k} (check): {CHECK_DETAIL[k]}"
    return None
