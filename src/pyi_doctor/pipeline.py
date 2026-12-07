"""``build_all``: the full pipeline in one call.

Order: portable (onedir) -> onefile (optional) -> licenses -> SBOM -> smoke
test -> signing (optional) -> installer (signed too) -> antivirus diagnosis ->
VirusTotal (optional) -> release folder + report.

Only the onedir build is fatal; every later step records its own status so
one missing tool (for example Inno Setup) does not stop the rest.

``target="win"`` on Linux/macOS uses the experimental Windows cross build
(:mod:`pyi_doctor.cross`): smoke testing and the installer compile are left
to a Windows machine; the Inno Setup script is written with relative paths.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import Callable, List, Optional

from . import antivirus as diag_mod
from . import installer as inst_mod
from . import licenses as lic_mod
from . import portable, release, sbom, smoke
from .config import Project
from .errors import CrossBuildUnsupported, PyiDoctorError, ToolNotFoundError
from .portable import Artifact
from .report import Report, Step, submission_notes

Logger = Callable[[str], None]


def _project_dict(p: Project) -> dict:
    return {
        "name": p.name,
        "version": p.version,
        "publisher": p.publisher,
        "description": p.description,
        "website": p.website,
        "app_id": p.effective_app_id,
        "console": p.console,
        "onefile": p.onefile,
        "upx": p.upx,
    }


class _Timer:
    def __enter__(self):
        self.t = time.monotonic()
        return self

    def __exit__(self, *exc):
        self.seconds = round(time.monotonic() - self.t, 2)
        return False


def _smoke_word(r: dict) -> str:
    """Short outcome of one start test; says that a running app is closed by pyi-doctor on purpose."""
    st = r.get("status")
    if st == "passed-alive":
        return f"passed-alive (ran {r.get('duration', 0):.0f}s, then closed by pyi-doctor on purpose)"
    if st == "passed-exit":
        return f"passed-exit (the app ended by itself, code {r.get('exit_code')})"
    return f"{st} ({r.get('message', '')})"


def build_all(
    project: Project,
    *,
    onefile: Optional[bool] = None,
    installer: bool = True,
    smoke_test: bool = True,
    diagnose: bool = True,
    defender: bool = True,
    licenses: bool = True,
    sbom_file: bool = True,
    release_dir: bool = True,
    github_tag: Optional[str] = None,
    github_repo: Optional[str] = None,
    target: Optional[str] = None,
    requirements: Optional[List[str]] = None,
    python_version: Optional[str] = None,
    inno_download: Optional[bool] = None,
    sign=None,
    virustotal: Optional[str] = None,
    log: Optional[Logger] = None,
    switch_python: bool = True,
) -> Report:
    """Run every step and return a :class:`Report` (also written to ``<output>/release``).

    ``target``: ``None``/``"native"`` builds for the current OS; ``"win"`` builds
    a Windows x64 exe (cross build when not running on Windows, experimental).
    ``inno_download``: when Inno Setup is not installed on Windows, download the
    pinned version into the cache first (default: on unless
    ``PYI_DOCTOR_NO_INNO_DOWNLOAD`` is set; ``False`` turns it off).
    ``sign``: a :class:`pyi_doctor.signing.SignConfig` to sign the exe files
    (before the installer is compiled) and the installer (experimental).
    ``virustotal``: ``"lookup"`` checks the release files' hashes on VirusTotal,
    ``"upload"`` also sends unknown files (shared with VirusTotal partners).
    ``switch_python``: on a Python newer than every PyInstaller release (3.16+), build with Python 3.14
    instead (downloaded with uv when needed; see :func:`pyi_doctor.pyswitch.auto_version`). ``False`` keeps
    this Python.
    """
    if virustotal not in (None, "lookup", "upload"):
        raise PyiDoctorError(f"unknown virustotal mode {virustotal!r}; use 'lookup' or 'upload'")
    if sign is not None:
        sign.validate()
    say: Logger = log or (lambda msg: None)
    if target not in (None, "native", "win"):
        raise PyiDoctorError(f"unknown target {target!r}; use 'native' or 'win'")
    if switch_python:
        from . import pyswitch

        switch_to = pyswitch.auto_version()
        if switch_to:
            say(pyswitch.switch_note(switch_to))
            kwargs = dict(onefile=onefile, installer=installer, smoke_test=smoke_test, diagnose=diagnose,
                          defender=defender, licenses=licenses, sbom_file=sbom_file, release_dir=release_dir,
                          github_tag=github_tag, github_repo=github_repo, target=target, requirements=requirements,
                          python_version=python_version, inno_download=inno_download, sign=sign,
                          virustotal=virustotal)
            return pyswitch.build_all_with(switch_to, project, kwargs, log=say)
    cross = target == "win" and sys.platform != "win32"
    report = Report(project=_project_dict(project))
    if cross:
        report.project["target"] = "windows-x64 (cross build, experimental)"
    artifacts: List[Artifact] = []
    want_onefile = project.onefile if onefile is None else onefile

    def record(name: str, status: str, message: str, seconds: float, **data) -> Step:
        st = Step(name, status, message, seconds, data)
        report.steps.append(st)
        say(f"[{status.upper():7}] {name}: {message}")
        return st

    # 1. portable onedir (fatal)
    say(f"Building {project.name} {project.version} (onedir{', Windows cross build' if cross else ''}) ...")
    onedir: Optional[Artifact] = None
    error: Optional[PyiDoctorError] = None
    xb = None  # prepared cross build
    with _Timer() as t:
        try:
            if cross:
                from .cross import prepare_windows

                xb = prepare_windows(project, requirements=requirements, python_version=python_version, log=say)
                onedir = xb.build(onefile=False)
            else:
                onedir = portable.build(project, onefile=False)
        except PyiDoctorError as exc:
            error = exc
    if onedir is None:
        extra = {"log_tail": getattr(error, "log_tail", "")}
        if isinstance(error, CrossBuildUnsupported):
            extra["reasons"] = error.reasons
            for r in error.reasons:
                say(f"          - {r}")
        record("portable", "failed", str(error).splitlines()[0], t.seconds, **extra)
        _finish(project, report, artifacts, [], release_dir, say, cross=cross)
        return report
    artifacts.append(onedir)
    if xb is not None:
        record("portable", "ok", f"{onedir.folder}", t.seconds, cross=xb.info())
    else:
        extra = {}
        msg = f"{onedir.folder}"
        if onedir.collected:
            extra["collected"] = onedir.collected
            msg += f" (bundled whole: {', '.join(onedir.collected)})"
            say(f"          bundled whole (native libraries, no PyInstaller hook): {', '.join(onedir.collected)}")
        missing = _missing_natives(project, onedir)
        status = "ok"
        if missing:
            extra["missing_natives"] = missing
            status = "warning"
            msg += "; native libraries not bundled: " + ", ".join(
                f"{k} ({', '.join(v[:2])}{', ...' if len(v) > 2 else ''})" for k, v in missing.items())
        qt_missing = _qt_platform_missing(project, onedir)
        if qt_missing:
            extra["qt_platform_missing"] = qt_missing
            status = "warning"
            msg += "; Qt platform plugin not bundled: " + ", ".join(qt_missing)
        record("portable", status, msg, t.seconds, **extra)

    # 2. onefile
    if want_onefile:
        say("Building onefile ...")
        with _Timer() as t:
            try:
                one = xb.build(onefile=True) if xb is not None else portable.build(project, onefile=True)
                artifacts.append(one)
                status, msg = "ok", str(one.path)
            except PyiDoctorError as exc:
                status, msg = "failed", str(exc).splitlines()[0]
        record("onefile", status, msg, t.seconds)
    else:
        record("onefile", "skipped", "onefile disabled", 0.0)

    # 3. licenses + 4. SBOM
    extra_release: List[Path] = []
    notices: Optional[Path] = None
    packages = []
    if licenses or sbom_file:
        with _Timer() as t:
            if xb is not None:
                packages, mode = xb.licenses(), "wheels"
            else:
                packages, mode = lic_mod.collect(getattr(onedir, "work", None) or project.work_path / "onedir")
        if licenses:
            notices = lic_mod.write(project.work_path / "THIRD_PARTY_LICENSES.txt", packages, app_name=project.name, mode=mode,
                                    python_version=xb.python_version if xb is not None else None)
            unknown = [p.name for p in packages if p.license == "UNKNOWN"]
            status = "warning" if unknown or mode not in ("toc", "wheels") else "ok"
            msg = f"{len(packages)} packages ({mode} mode)"
            if unknown:
                msg += f"; license unknown: {', '.join(unknown[:5])}" + (" ..." if len(unknown) > 5 else "")
            record("licenses", status, msg, t.seconds, mode=mode, summary=lic_mod.summary(packages),
                   packages=[p.to_dict() for p in packages])
            # Place the notice next to the portable exe so the zip and installer carry it.
            if onedir.folder:
                (onedir.folder / notices.name).write_bytes(notices.read_bytes())
            for a in artifacts:
                if a.kind == "onefile":
                    (a.path.parent / notices.name).write_bytes(notices.read_bytes())
            extra_release.append(notices)
        else:
            record("licenses", "skipped", "disabled", 0.0)
        if sbom_file:
            sb = sbom.write(project.work_path / f"{project.name}-{project.version}.cdx.json", project, packages)
            extra_release.append(sb)
            record("sbom", "ok", f"CycloneDX 1.5, {len(packages)} components", 0.0)
        else:
            record("sbom", "skipped", "disabled", 0.0)
    else:
        record("licenses", "skipped", "disabled", 0.0)
        record("sbom", "skipped", "disabled", 0.0)

    # 5. smoke test
    if smoke_test and cross:
        record("smoke", "skipped", "cross build: start the exe on Windows (see the example GitHub Actions workflow)", 0.0)
    elif smoke_test:
        results = []
        with _Timer() as t:
            for a in artifacts:
                if a.kind not in ("onedir", "onefile"):
                    continue
                say(f"Smoke testing {a.kind} ...")
                try:
                    r = smoke.run(a.path, args=project.smoke_args, timeout=project.smoke_timeout)
                except OSError as exc:  # never let the start test stop the whole build
                    r = smoke.SmokeResult(False, "error", None, 0.0, message=f"start test could not run: {exc}")
                d = r.to_dict()
                d["target"] = a.kind
                results.append(d)
        failed = [r for r in results if not r["ok"]]
        msg = "; ".join(f"{r['target']}: {_smoke_word(r)}" for r in results)
        record("smoke", "failed" if failed else "ok", msg, t.seconds, results=results)
    else:
        record("smoke", "skipped", "disabled", 0.0)

    # 6. signing (exe files; the installer is signed after it is compiled)
    signed: List[dict] = []
    sign_seconds = 0.0

    def do_sign(paths: List[Path]) -> None:
        nonlocal sign_seconds
        from .signing import sign as sign_files

        with _Timer() as st:
            try:
                for r in sign_files(paths, sign):
                    signed.append(r.to_dict())
                    say(f"          sign {Path(r.path).name}: {r.message}")
            except (PyiDoctorError, ToolNotFoundError) as exc:
                signed.extend({"path": str(x), "ok": False, "message": str(exc).splitlines()[0]} for x in paths)
        sign_seconds += st.seconds

    sign_windows = sys.platform == "win32" or cross
    if sign is not None and sign_windows:
        say("Signing ...")
        do_sign([a.path for a in artifacts if a.kind in ("onedir", "onefile")])

    # 7. installer
    if installer and cross:
        with _Timer() as t:
            iss = inst_mod.write_iss_relative(project, onedir.folder)
        record("installer", "skipped", f"Inno Setup runs on Windows; script with relative paths written to {iss}",
               t.seconds, iss=str(iss))
    elif installer:
        with _Timer() as t:
            iscc = inst_mod.find_iscc()
            fetch_err = None
            if iscc is None and sys.platform == "win32":
                try:
                    iscc = inst_mod.ensure_iscc(download=inno_download, log=say)
                except (PyiDoctorError, ToolNotFoundError) as exc:
                    fetch_err = str(exc).splitlines()[0]
            iss = inst_mod.write_iss(project, onedir.folder, iscc=iscc)
            if sys.platform != "win32":
                status, msg = "skipped", f"installer needs Windows; script written to {iss}"
            elif iscc is None:
                status, msg = "skipped", f"{fetch_err or 'Inno Setup not found'}; script written to {iss}"
            else:
                try:
                    inst = inst_mod.compile_iss(project, iss, iscc)
                    artifacts.append(inst)
                    status, msg = "ok", str(inst.path)
                    if sign is not None and sign_windows:
                        do_sign([inst.path])
                except (PyiDoctorError, ToolNotFoundError) as exc:
                    status, msg = "failed", str(exc).splitlines()[0]
        record("installer", status, msg, t.seconds, iss=str(iss))
    else:
        record("installer", "skipped", "disabled", 0.0)
    if sign is not None and not sign_windows:
        record("sign", "skipped", "Authenticode signing applies to Windows builds", 0.0)
    elif sign is not None:
        bad = [s_ for s_ in signed if not s_["ok"]]
        msg = f"{len(signed) - len(bad)}/{len(signed)} file(s) signed ({sign.method})"
        if bad:
            msg += f"; {bad[0]['message']}"
        record("sign", "failed" if bad else "ok", msg, sign_seconds, files=signed)

    # 8. diagnosis
    if diagnose:
        results = []
        with _Timer() as t:
            for a in artifacts:
                say(f"Diagnosing {a.path.name} ...")
                icon = (project.icon is not None) if a.kind != "installer" else None
                is_inst = a.kind == "installer"
                d = diag_mod.diagnose(a.path, icon_configured=icon, defender=defender,
                                      bootloader="n/a" if is_inst else None, expect_pyinstaller=not is_inst)
                results.append(d.to_dict())
        detected = [r for r in results if r["defender"]["status"] == "detected"]
        worst = max((r["score"] for r in results), default=0)
        msg = f"highest risk score {worst}/100 ({diag_mod.level_for(worst)})"
        if detected:
            msg += f"; Defender detection on {len(detected)} file(s)"
        record("diagnose", "warning" if detected or worst >= 50 else "ok", msg, t.seconds, results=results)
    else:
        record("diagnose", "skipped", "disabled", 0.0)

    # 9. VirusTotal (opt-in)
    vt_results = []
    if virustotal:
        from . import virustotal as vt

        with _Timer() as t:
            for a in artifacts:
                say(f"VirusTotal {a.path.name} ...")
                vt_results.append(vt.scan(a.path, upload=virustotal == "upload"))
        flagged = [r for r in vt_results if r.flagged]
        errors = [r for r in vt_results if r.status in ("error", "no_key")]
        parts = [f"{Path(r.path).name}: " + (f"{r.flagged}/{r.engines}" if r.status in ("found", "uploaded")
                                              else r.status) for r in vt_results]
        msg = "; ".join(parts) or "no files"
        if errors:
            msg += f" ({errors[0].message})"
        record("virustotal", "warning" if flagged or errors else "ok", msg, t.seconds,
               results=[r.to_dict() for r in vt_results])

    files = _finish(project, report, artifacts, extra_release, release_dir, say, cross=cross, vt_results=vt_results)

    # 10. GitHub upload (opt-in)
    if github_tag:
        with _Timer() as t:
            try:
                msg = release.upload_github(github_tag, files, repo=github_repo,
                                            notes_file=project.release_path / "report.md")
                status = "ok"
            except PyiDoctorError as exc:
                status, msg = "failed", str(exc)
        record("github", status, msg, t.seconds)
        _write_reports(project, report)
    return report


def _finish(project: Project, report: Report, artifacts: List[Artifact], extra: List[Path], release_dir: bool, say: Logger,
            cross: bool = False, vt_results=None) -> List[Path]:
    report.artifacts = [a.to_dict() for a in artifacts]
    files: List[Path] = []
    if release_dir and artifacts:
        with _Timer() as t:
            files = release.collect(project, artifacts, extra, tag="win64" if cross else None)
            notes = project.release_path / "av-submission-notes.txt"
            exe_files = [f for f in files if f.suffix.lower() in (".exe", ".zip", "")]
            text = submission_notes(report.project, release.file_entries(exe_files), report.environment)
            if vt_results and any(r.detections for r in vt_results):
                from .virustotal import notes_section

                text += notes_section(vt_results)
            notes.write_text(text, encoding="utf-8")
            files.append(notes)
        report.steps.append(Step("release", "ok", str(project.release_path), t.seconds, {"files": [f.name for f in files]}))
        say(f"[OK     ] release: {project.release_path}")
    _write_reports(project, report)
    return files


def _missing_natives(project: Project, onedir) -> dict:
    """Native libraries of packages the app imports that are not in the onedir folder (see :mod:`.natives`)."""
    try:
        from .autodetect import app_imports
        from .natives import missing_in_bundle

        if onedir.folder is None or not project.entry_path.is_file():
            return {}
        mods = {m.split(".")[0] for m in app_imports(project.entry_path)}
        bundled = lic_mod.bundled_modules(onedir.work) if onedir.work else set()
        if bundled:
            mods &= bundled
        mods -= set(project.excludes)
        return missing_in_bundle(mods, onedir.folder)
    except Exception:  # noqa: BLE001 - a check only
        return {}


def _qt_platform_missing(project: Project, onedir) -> List[str]:
    """Qt bindings bundled with their GUI module but without a platform plugin (see :mod:`.natives`)."""
    try:
        from .natives import qt_platform_missing

        if onedir.folder is None:
            return []
        return qt_platform_missing(["PySide6", "PyQt6", "PySide2", "PyQt5"], onedir.folder)
    except Exception:  # noqa: BLE001 - a check only
        return []


def _write_reports(project: Project, report: Report) -> None:
    out = project.release_path
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(report.to_json(), encoding="utf-8")
    (out / "report.md").write_text(report.to_markdown(), encoding="utf-8")
