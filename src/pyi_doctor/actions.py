"""Next steps after a build as structured actions.

Each :class:`Action` has a stable ``kind`` (see :data:`KINDS`), a one-line
``text`` for people and, for setting changes, the ``key`` and ``value`` to
apply. Actions with ``auto=True`` can be applied without a person deciding
(``pyi-doctor build --fix``, :func:`pyi_doctor.fix.build_with_fixes`): they only
add entries to ``hidden_imports``, ``add_data`` or ``collect_all``.

The rules are heuristics based on the start-test output; a suggested change
can be wrong. Review applied changes before a release.
"""

from __future__ import annotations

import importlib.util
import re
from dataclasses import asdict, dataclass
from pathlib import Path, PurePosixPath
from typing import Any, List, Optional

KINDS = {
    "add_hidden_import": "add a module to hidden_imports",
    "add_data": "bundle a file or folder with add_data",
    "install_package": "install a package in the build environment",
    "fix_data_path": "load a data file relative to the app folder instead of the working folder",
    "native_dependency": "a DLL or shared library failed to load",
    "collect_all": "bundle a whole package (its DLLs and data files were left out)",
    "qt_platform_plugin": "the Qt platform plugin was left out (the exe cannot open a window)",
    "cross_build_unsupported": "the Windows cross build cannot build this app",
    "build_error": "PyInstaller failed",
    "rerun_smoke": "re-run only the start test",
    "install_inno_setup": "get Inno Setup to compile the installer",
    "compile_on_windows": "compile the installer on Windows",
    "installer_failed": "the Inno Setup compile failed",
    "antivirus_risk": "an antivirus false-positive risk factor",
    "defender_detection": "Microsoft Defender flagged a file",
    "virustotal_detection": "VirusTotal engines flagged a file",
    "virustotal_error": "the VirusTotal lookup did not finish",
    "sign_failed": "code signing failed",
    "license_unknown": "license metadata missing",
    "set_app_id": "set a fixed app_id",
    "save_settings": "save guessed settings",
    "note": "other",
}

# import name -> pip package name, for common packages whose names differ
PIP_NAMES = {
    "cv2": "opencv-python", "PIL": "Pillow", "yaml": "PyYAML", "sklearn": "scikit-learn", "bs4": "beautifulsoup4",
    "win32api": "pywin32", "win32con": "pywin32", "win32gui": "pywin32", "pywintypes": "pywin32",
    "win32com": "pywin32", "dateutil": "python-dateutil", "dotenv": "python-dotenv", "Crypto": "pycryptodome",
    "Cryptodome": "pycryptodomex", "serial": "pyserial", "usb": "pyusb", "magic": "python-magic",
    "docx": "python-docx", "pptx": "python-pptx", "fitz": "PyMuPDF", "jwt": "PyJWT", "OpenSSL": "pyOpenSSL",
    "attr": "attrs", "google.protobuf": "protobuf", "wx": "wxPython", "gi": "PyGObject", "skimage": "scikit-image",
}

_MEI_RE = re.compile(r"(?:^|[\\/])(?:_internal|_MEI\w+)[\\/](.+)$")


@dataclass
class Action:
    kind: str
    text: str
    key: Optional[str] = None  # setting to change
    value: Any = None  # value to add / set
    auto: bool = False  # safe to apply automatically (adds to hidden_imports / add_data)

    def to_dict(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v not in (None, False) or k == "auto"}


def _installed(module: str) -> Optional[bool]:
    """Whether ``module``'s top-level package is importable by this Python (``None`` if unknown)."""
    top = module.split(".", 1)[0]
    if not top.isidentifier():
        return None
    try:
        return importlib.util.find_spec(top) is not None
    except (ImportError, ValueError):
        return None


def module_actions(modules: List[str]) -> List[Action]:
    out: List[Action] = []
    from ._env import find

    tops = [m.split(".", 1)[0] for m in modules]
    seen = find(t for t in tops if t.isidentifier())  # a fresh interpreter, as PyInstaller sees it
    for mod in modules:
        top = mod.split(".", 1)[0]
        installed = seen.get(top) if top in seen else _installed(mod)
        if installed is False:
            top = mod.split(".", 1)[0]
            pip = PIP_NAMES.get(top, top)
            out.append(Action("install_package", f"module '{mod}' is not installed in the build environment: "
                                                 f"pip install {pip}, then rebuild", value=pip))
        else:
            out.append(Action("add_hidden_import",
                              f"add '{mod}' to hidden_imports (or check that the package is installed in the build environment)",
                              key="hidden_imports", value=mod, auto=installed is True))
    return out


def file_actions(files: List[str], project=None) -> List[Action]:
    """Actions for files reported as missing at runtime."""
    out: List[Action] = []
    root = Path(project.root) if project is not None else None
    for f in files:
        f = f.replace("\\\\", "\\")  # repr() in the error message doubles Windows backslashes
        m = _MEI_RE.search(f)
        rel = re.sub(r"/+", "/", m.group(1).replace("\\", "/")).strip("/") if m else None
        if rel is None:
            raw = f.replace("\\", "/")
            if not PurePosixPath(raw).is_absolute() and not re.match(r"^[A-Za-z]:/", raw):
                out.append(Action("fix_data_path",
                                  f"file '{f}' is opened relative to the working folder; build the path from "
                                  f"sys._MEIPASS (bundled) or the exe folder, and bundle it with add_data",
                                  value=f))
                if root is not None and (root / raw).exists():
                    dest = str(PurePosixPath(raw).parent) if (root / raw).is_file() else raw
                    out.append(Action("add_data", f"bundle '{raw}' with add_data = [\"{raw}={dest}\"]",
                                      key="add_data", value=f"{raw}={dest}"))
                continue
            out.append(Action("note", f"file '{f}' was not found at runtime; bundle it with add_data and "
                                      f"load it relative to sys._MEIPASS", value=f))
            continue
        src = None
        if root is not None:
            cand = root / rel
            if cand.exists():
                src = rel
            else:
                # 'assets/logo.png' may live in the project under another parent folder name
                hits = [p for p in root.rglob(PurePosixPath(rel).name)
                        if p.is_file() and not _ignored(p, root)][:2]
                if len(hits) == 1:
                    src = hits[0].relative_to(root).as_posix()
        dest = str(PurePosixPath(rel).parent)
        if src is not None:
            out.append(Action("add_data", f"bundle '{src}' with add_data = [\"{src}={dest}\"]",
                              key="add_data", value=f"{src}={dest}", auto=True))
        else:
            out.append(Action("note", f"file '{rel}' was not found at runtime and not in the project folder; "
                                      f"add it to the project and to add_data (destination '{dest}')", value=rel))
    return out


def _ignored(p: Path, root: Path) -> bool:
    parts = p.relative_to(root).parts
    return any(x in ("dist", "build", ".git", ".venv", "venv", "__pycache__", "node_modules") for x in parts)


def actions_for(report, project=None) -> List["Action"]:
    """Structured next steps for ``report``, most important first (no duplicates)."""
    from .summary import INNO_SETUP_URL

    acts: List[Action] = []
    seen = set()

    def add(a: Action) -> None:
        key = (a.kind, a.text)
        if a.text and key not in seen:
            seen.add(key)
            acts.append(a)

    port = report.step("portable")
    if port and port.status == "failed":
        for r in port.data.get("reasons") or []:
            add(Action("cross_build_unsupported", f"cross build: {r}", value=r))
        log_tail = str(port.data.get("log_tail") or "")
        for a in module_actions(_modules_in_log(log_tail)):
            add(a)
        add(Action("build_error", "run 'pyi-doctor check' to find setting and environment problems"))
        if log_tail:
            add(Action("build_error", "see the PyInstaller output above / in the build folder for the first error"))
    if port and port.status != "failed":
        for pkg, files in (port.data.get("missing_natives") or {}).items():
            add(Action("collect_all", f"{pkg}: {', '.join(files[:3])} not bundled; add {pkg!r} to collect_all",
                       key="collect_all", value=pkg, auto=True))
        for pkg in port.data.get("qt_platform_missing") or []:
            add(Action("qt_platform_plugin", f"{pkg}: Qt platform plugin (plugins/platforms) not bundled; check that "
                                             f"'python -c \"import {pkg}.QtGui\"' works in the building Python, "
                                             "then rebuild", value=pkg))
    smoke = report.step("smoke")
    if smoke and smoke.status == "failed":
        for r in smoke.data.get("results") or []:
            structured = False
            for a in module_actions(r.get("missing_modules") or []):
                add(a)
                structured = True
            for a in file_actions(r.get("missing_files") or [], project):
                add(a)
                structured = True
            if r.get("dll_errors"):
                add(Action("native_dependency", "a DLL failed to load; check that the Visual C++ runtime and "
                                                "native dependencies are bundled", value=r["dll_errors"][0]))
                structured = True
            for t in r.get("suggestions") or []:
                if not structured or t.startswith("running under Wine"):
                    add(Action("note", t))
        exe = next((a["path"] for a in report.artifacts if a.get("kind") in ("onedir", "onefile")), "<exe>")
        add(Action("rerun_smoke", f"after fixing, rebuild; to re-run only the start test: pyi-doctor smoke \"{exe}\"",
                   value=exe))
    inst = report.step("installer")
    if inst and inst.status == "skipped" and "download failed" in inst.message:
        add(Action("install_inno_setup", "Inno Setup download failed: check the network and rebuild, "
                                         f"or install Inno Setup 6.3+ ({INNO_SETUP_URL})"))
    elif inst and inst.status == "skipped" and ("Inno Setup not found" in inst.message
                                                or "compiler (ISCC.exe) not found" in inst.message):
        add(Action("install_inno_setup", f"install Inno Setup 6.3+ ({INNO_SETUP_URL}) or allow the automatic "
                                         "download to get the setup.exe"))
    elif inst and inst.status == "skipped" and "needs Windows" in inst.message:
        add(Action("compile_on_windows", "compile the .iss script on Windows with Inno Setup, or build there to get "
                                         "the setup.exe", value=inst.data.get("iss")))
    elif inst and inst.status == "failed":
        add(Action("installer_failed", "installer failed: check the .iss script and Inno Setup version (6.3+)"))
    diag = report.step("diagnose")
    if diag and diag.data.get("results"):
        keys = set()
        for r in diag.data["results"]:
            for f in r.get("factors") or []:
                if f["key"] in keys or f["key"] in ("stock_bootloader",):
                    continue
                keys.add(f["key"])
                add(Action("antivirus_risk", f"antivirus risk: {f['label']} -> {f['advice']}", value=f["key"]))
            if r.get("defender", {}).get("status") == "detected":
                add(Action("defender_detection",
                           "Defender flagged a file: submit it with the text in av-submission-notes.txt"))
    sg = report.step("sign")
    if sg and sg.status == "failed":
        add(Action("sign_failed", f"signing failed: {sg.message}; check the certificate settings "
                                  "(PYI_DOCTOR_SIGN_* variables) and the signing tool", value=sg.message))
    vt = report.step("virustotal")
    if vt and vt.data.get("results"):
        for r in vt.data["results"]:
            name = Path(r["path"]).name
            if r.get("detections"):
                engines = ", ".join(d["engine"] for d in r["detections"][:5])
                add(Action("virustotal_detection", f"{name}: {r['flagged']}/{r['engines']} VirusTotal engines "
                                                   f"({engines}); report false positives with the pages in "
                                                   "av-submission-notes.txt", value=r.get("link")))
            elif r.get("status") in ("error", "no_key"):
                add(Action("virustotal_error", f"{name}: VirusTotal {r['status']}: {r.get('message')}"))
    lic = report.step("licenses")
    if lic and lic.status == "warning":
        add(Action("license_unknown", "some bundled packages have no license metadata; check THIRD_PARTY_LICENSES.txt"))
    if project is not None and not getattr(project, "app_id", None):
        add(Action("set_app_id", "set a fixed app_id before the first release ('pyi-doctor init --write' writes one)",
                   key="app_id"))
    if project is not None and getattr(project, "detected", None):
        add(Action("save_settings", "settings were guessed; save them with 'pyi-doctor init --write' to review and keep them"))
    return acts


def _modules_in_log(text: str) -> List[str]:
    """Modules named in PyInstaller's own errors (e.g. a hidden import that is not installed)."""
    out: List[str] = []
    for m in re.finditer(r"ModuleNotFoundError: No module named '([\w.]+)'", text):
        if m.group(1) not in out:
            out.append(m.group(1))
    return out
