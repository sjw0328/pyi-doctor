"""Command-line interface: ``pyi-doctor <command>``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from . import __version__
from . import antivirus as diag_mod
from . import installer as inst_mod
from . import smoke as smoke_mod
from .config import SAMPLE_CONFIG, Project
from .errors import PyiDoctorError


def _add_project_args(p: argparse.ArgumentParser, *, settings: bool = False) -> None:
    p.add_argument("path", nargs="?",
                   help="entry script, project folder or pyproject.toml (default: current folder; "
                        "settings are guessed when there is no [tool.pyi-doctor])")
    p.add_argument("--config", default="pyproject.toml", help="pyproject.toml with [tool.pyi-doctor] (default: %(default)s)")
    p.add_argument("--entry", help="entry script (overrides config)")
    p.add_argument("--name", help="application name (overrides config)")
    p.add_argument("--app-version", dest="version", help="application version (overrides config)")
    if settings:
        p.add_argument("--display-name", help="name shown in the installer and Start menu")
        p.add_argument("--publisher", help="publisher / company name")
        p.add_argument("--icon", help=".ico file")
        p.add_argument("--console", action=argparse.BooleanOptionalAction, default=None,
                       help="command-line app (--no-console: window app)")


def _add_brief(p: argparse.ArgumentParser) -> None:
    p.add_argument("--brief", action=argparse.BooleanOptionalAction, default=None,
                   help="short output: only problems and next steps (for AI agents / CI logs). "
                        "Default: on when PYI_DOCTOR_BRIEF=1 or an AI coding agent is detected")


def _brief(args: argparse.Namespace) -> bool:
    from .summary import brief_default

    b = getattr(args, "brief", None)
    return brief_default() if b is None else bool(b)


def _dumps(data, brief: bool) -> str:
    if brief:
        return json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return json.dumps(data, indent=2, ensure_ascii=False)


def _overrides(args: argparse.Namespace) -> dict:
    keys = ("entry", "name", "version", "display_name", "publisher", "icon", "console")
    return {k: getattr(args, k, None) for k in keys if getattr(args, k, None) is not None}


def _load_project(args: argparse.Namespace, *, quiet: bool = False, brief: bool = False) -> Project:
    """Project from PATH / --config / the current folder; missing settings are guessed."""
    overrides = _overrides(args)
    path = getattr(args, "path", None)
    if path is None:
        cfg = Path(args.config)
        if cfg.is_file():
            path = cfg
        elif args.config != "pyproject.toml":
            raise PyiDoctorError(f"{cfg} not found")
        else:
            path = Path.cwd()
    project = Project.load(path, **overrides)
    if project.detected and not quiet and brief:
        from .summary import guessed_line

        print(guessed_line(project.detected), file=sys.stderr)
    elif project.detected and not quiet:
        print("Guessed settings (save them with 'pyi-doctor init --write'):", file=sys.stderr)
        for note in project.detected:
            print(f"  {note}", file=sys.stderr)
    return project


def cmd_build(args: argparse.Namespace) -> int:
    from . import preflight
    from .pipeline import build_all
    from .summary import result_dict, summary_lines

    brief = _brief(args)
    as_json = args.json
    project = _load_project(args, quiet=args.quiet or as_json, brief=brief)
    auto = None
    if not getattr(args, "python", None) and not getattr(args, "no_python_switch", False):
        from . import pyswitch

        auto = pyswitch.auto_version()
        if auto and not as_json:
            print(pyswitch.switch_note(auto), file=sys.stderr)
    if getattr(args, "python", None) or auto:
        from . import pyswitch

        version = auto or pyswitch.parse_version(args.python)
        if not pyswitch.is_running(version):
            raw = list(getattr(args, "raw_argv", None) or ["build"])
            rest = raw[raw.index("build") + 1:] if "build" in raw else raw
            return pyswitch.run_build(version, pyswitch.strip_python_arg(rest), project,
                                      target=args.target, requirement_files=[Path(r) for r in args.requirements or []])
    if not args.no_check:
        checks = [c for c in preflight.run_checks(project, target=args.target) if c.status == "failed"]
        if checks:
            if as_json:
                print(_dumps({"ok": False, "stopped": "check", "problems": [c.to_dict() for c in checks]}, brief))
                return 1
            print("Stopped before building:", file=sys.stderr)
            for c in checks:
                print(f"  - {c.message}" + (f"\n    -> {c.fix}" if c.fix else ""), file=sys.stderr)
            print("(run 'pyi-doctor check' for details, or --no-check to build anyway)", file=sys.stderr)
            return 1
    reqs = None
    if args.requirements:
        reqs = list(project.requirements) + [f"-r {f}" for f in args.requirements]
    if args.quiet or brief:
        log = None
    elif as_json:
        def log(msg: str) -> None:
            print(msg, file=sys.stderr)
    else:
        log = print
    kwargs = dict(
        target=args.target,
        requirements=reqs,
        python_version=args.python_version,
        onefile=True if args.onefile else None,
        installer=not args.no_installer,
        smoke_test=not args.no_smoke,
        diagnose=not args.no_diagnose,
        defender=not args.no_defender,
        licenses=not args.no_licenses,
        sbom_file=not args.no_sbom,
        github_tag=args.github_release,
        github_repo=args.github_repo,
        inno_download=False if args.no_inno_download else None,
        sign=_sign_config(args) if args.sign else None,
        virustotal=args.virustotal,
        switch_python=False,  # decided above (auto switch or --no-python-switch)
    )
    applied = []
    if args.fix:
        from .fix import build_with_fixes

        report, applied = build_with_fixes(project, rounds=args.max_rounds, log=log, **kwargs)
    else:
        report = build_all(project, log=log, **kwargs)
    saved = None
    if applied and args.write:
        saved = _save_fixes(args, project, applied)
        try:  # the saved settings replace the guesses (fixed app_id, no 'settings were guessed' tip)
            project = Project.load(saved)
        except PyiDoctorError:
            pass
    if as_json:
        out = result_dict(report, project, brief=brief, applied=applied)
        if saved:
            out["saved_to"] = str(saved)
        print(_dumps(out, brief))
    elif brief:
        from .summary import brief_lines

        print("\n".join(brief_lines(report, project)))
    else:
        if not args.quiet:
            print("\n".join(summary_lines(report, project)))
        print(f"\nReport: {project.release_path / 'report.md'}")
    if applied and not as_json:
        fixes = ", ".join(f"{a.key} += {a.value}" for a in applied)
        print(f"fixed: {fixes}")
        if saved:
            print(f"saved to {saved}")
        elif not args.write:
            print("(not saved; add --write to keep them in pyproject.toml)")
    if args.open:
        from .gui import open_folder

        folder = project.release_path if project.release_path.is_dir() else project.output_path
        if folder.is_dir():
            open_folder(folder)
    return 0 if report.ok else 1


def _sign_config(args: argparse.Namespace):
    from .signing import SignConfig

    cfg = SignConfig.from_env(pfx=args.sign_pfx, thumbprint=args.sign_thumbprint, dlib=args.sign_dlib,
                              metadata=args.sign_metadata, timestamp_url=args.timestamp_url)
    cfg.validate()
    return cfg


def _add_sign_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--sign-pfx", metavar="FILE", help=".pfx certificate (password from PYI_DOCTOR_SIGN_PASSWORD)")
    p.add_argument("--sign-thumbprint", metavar="SHA1", help="certificate in the Windows certificate store")
    p.add_argument("--sign-dlib", metavar="DLL", help="Azure Artifact Signing: Azure.CodeSigning.Dlib.dll")
    p.add_argument("--sign-metadata", metavar="JSON", help="Azure Artifact Signing: metadata.json")
    p.add_argument("--timestamp-url", metavar="URL", help="RFC 3161 timestamp server ('none' = no timestamp)")


def cmd_scan(args: argparse.Namespace) -> int:
    from . import virustotal as vt

    brief = _brief(args)
    results = []
    for path in args.files:
        p = Path(path)
        if not p.is_file():
            print(f"{p}: not found", file=sys.stderr)
            return 2
        results.append(vt.scan(p, upload=args.upload, wait=args.wait))
    if args.json:
        print(_dumps([r.brief_dict() if brief else r.to_dict() for r in results], brief))
    else:
        for r in results:
            print("\n".join(vt.scan_lines(r, brief=brief)))
    if any(r.status in ("error", "no_key") for r in results):
        return 1
    return 1 if args.fail_on_detection and any(r.flagged for r in results) else 0


def cmd_sign(args: argparse.Namespace) -> int:
    from .signing import sign

    files = [Path(f) for f in args.files]
    for f in files:
        if not f.is_file():
            print(f"{f}: not found", file=sys.stderr)
            return 2
    results = sign(files, _sign_config(args))
    if args.json:
        print(_dumps([r.to_dict() for r in results], _brief(args)))
    else:
        for r in results:
            print(f"{'signed' if r.ok else 'FAILED'}: {r.path}" + ("" if r.ok else f" - {r.message}"))
    return 0 if all(r.ok for r in results) else 1


def _save_fixes(args: argparse.Namespace, project: Project, applied) -> Path:
    from .fix import save_fixes

    cfg = None if args.config == "pyproject.toml" else Path(args.config).resolve()
    return save_fixes(project, applied, cfg)


def cmd_check(args: argparse.Namespace) -> int:
    from . import preflight

    project, error = None, None
    try:
        project = _load_project(args, quiet=True)
    except PyiDoctorError as exc:
        error = str(exc)
    checks = preflight.run_checks(project, target=args.target, load_error=error)
    brief = _brief(args)
    if args.json:
        shown = [c for c in checks if c.status in ("failed", "warning")] if brief else checks
        print(_dumps([c.to_dict() for c in shown], brief))
    else:
        print("\n".join(preflight.check_lines(checks, brief=brief)))
    return 1 if any(c.status == "failed" for c in checks) else 0


def cmd_diagnose(args: argparse.Namespace) -> int:
    results = []
    for path in args.files:
        p = Path(path)
        if not p.is_file():
            print(f"{p}: not found", file=sys.stderr)
            return 2
        results.append(diag_mod.diagnose(p, defender=not args.no_defender, icon_configured=args.icon))
    brief = _brief(args)
    if brief:
        from .summary import brief_dict, diagnosis_brief

        if args.json:
            print(_dumps([brief_dict(r) for r in results], True))
        else:
            print("\n".join(diagnosis_brief(r) for r in results))
        return 0
    if args.json:
        print(_dumps([r.to_dict() for r in results], False))
        return 0
    from .gui import diagnosis_lines

    for r in results:
        print("\n".join(diagnosis_lines(r)))
    return 0


def cmd_smoke(args: argparse.Namespace) -> int:
    r = smoke_mod.run(Path(args.exe), args=args.args, timeout=args.timeout, isolate=not args.no_isolate,
                      expect_exit_code=args.expect_exit_code, minimized=not args.show)
    brief = _brief(args)
    if args.json:
        d = r.to_dict()
        if brief:
            d = {k: v for k, v in d.items() if v not in ([], "", None)}
            if "output_tail" in d:
                d["output_tail"] = "\n".join(d["output_tail"].splitlines()[-10:])
        print(_dumps(d, brief))
    else:
        print(f"{'PASSED' if r.ok else 'FAILED'}: {r.status} - {r.message} ({r.duration}s)")
        if r.status == "passed-alive":
            print("The app was still running, so the test closed it on purpose (not a crash).")
        for tip in r.suggestions:
            print(f"  - {tip}")
        if not r.ok and r.output_tail:
            tail = r.output_tail.splitlines()
            print("--- output (last lines) ---")
            print("\n".join(tail[-10:] if brief else tail))
    return 0 if r.ok else 1


def cmd_iss(args: argparse.Namespace) -> int:
    project = _load_project(args, quiet=True)
    onedir = Path(args.source) if args.source else project.output_path / "portable" / project.name
    iss = inst_mod.write_iss(project, onedir.resolve(), iscc=inst_mod.find_iscc())
    print(iss)
    return 0


def init_text(path: Path, entry: Optional[str] = None) -> str:
    """``[tool.pyi-doctor]`` text for the project next to ``path``, filled with guessed values and a new app_id."""
    from .autodetect import config_text, detect, new_app_id
    from .config import _load_toml, _merge_project_table

    folder = path.parent if path.suffix else path
    det = detect(folder, entry=entry)
    if "entry" not in det.values:
        return SAMPLE_CONFIG
    from_project = _merge_project_table(_load_toml(path)) if path.is_file() else {}
    values = dict(det.values)
    for k in ("name", "version", "description", "publisher"):
        if k in from_project:
            values.pop(k, None)  # already in [project]; pyi-doctor falls back to it
    if "version" not in from_project:
        values.setdefault("version", "1.0.0")
    if "publisher" not in from_project:
        values["publisher"] = "Your Name"
    values["app_id"] = new_app_id()
    values.setdefault("console", False)
    values["onefile"] = False
    values["languages"] = ["english", "korean"]
    return config_text(values)


def cmd_init(args: argparse.Namespace) -> int:
    path = Path(args.config)
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if args.write and "[tool.pyi-doctor]" in text:
        print(f"{path} already has [tool.pyi-doctor]", file=sys.stderr)
        return 1
    block = init_text(path.resolve(), entry=args.entry)
    if not args.write:
        print(block, end="")
        return 0
    sep = "" if not text or text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
    path.write_text(text + sep + block, encoding="utf-8")
    print(f"added [tool.pyi-doctor] to {path}")
    if block != SAMPLE_CONFIG:
        print("review the values (publisher, icon, console); keep app_id unchanged after your first release")
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    from . import bundle

    brief = _brief(args)
    results = []
    for path in args.files:
        p = Path(path)
        if p.is_dir():  # onedir folder: use the exe inside it
            named = [p / (p.name + ".exe"), p / p.name]  # dist/portable/<name>/<name>(.exe)
            exes = [x for x in named if x.is_file()] or sorted(
                x for x in p.iterdir() if x.is_file() and (x.suffix.lower() == ".exe" or
                                                           (not x.suffix and x.stat().st_mode & 0o111)))
            if not exes:
                print(f"{p}: no executable in this folder", file=sys.stderr)
                return 2
            p = exes[0]
        if not p.is_file():
            print(f"{p}: not found", file=sys.stderr)
            return 2
        results.append(bundle.inspect(p))
    if args.json:
        print(_dumps([r.brief_dict() if brief else r.to_dict() for r in results], brief))
    else:
        for r in results:
            print("\n".join(bundle.bundle_lines(r, brief=brief)))
    return 0 if all(r.readable for r in results) else 1


def cmd_compare(args: argparse.Namespace) -> int:
    from . import bundle

    for f in (args.old, args.new):
        if not Path(f).is_file():
            print(f"{f}: not found", file=sys.stderr)
            return 2
    c = bundle.compare(args.old, args.new)
    brief = _brief(args)
    if args.json:
        print(_dumps(c, brief))
    else:
        print("\n".join(bundle.compare_lines(c, brief=brief)))
    return 0


def cmd_explain(args: argparse.Namespace) -> int:
    from .explain import explain, topics

    if not args.key:
        print("\n".join(topics()))
        return 0
    text = explain(args.key)
    if text is None:
        print(f"unknown key {args.key!r}; 'pyi-doctor explain' lists them", file=sys.stderr)
        return 2
    print(text)
    return 0


def cmd_mcp(args: argparse.Namespace) -> int:
    from .mcp import serve

    return serve()


QUICKREF = """\
pyi-doctor quick reference (short output: --brief, auto-on for AI agents; PYI_DOCTOR_BRIEF=0 turns it off)
  pyi-doctor check [PATH]             settings + environment problems; exit 1 = would stop the build
  pyi-doctor build [PATH] --json      build exe + installer, start test, AV risk, licenses -> dist/release
  pyi-doctor build --fix --write      add missing hidden_imports/add_data from the start test, rebuild, save
  build --target win | --python 3.14  Windows exe from Linux/macOS (experimental) | exe with that Python
  pyi-doctor init --write             save guessed settings + fixed app_id to pyproject.toml [tool.pyi-doctor]
  pyi-doctor diagnose X.exe --json    AV risk factors (brief JSON: score, level, factor keys)
  pyi-doctor inspect X.exe            bundled modules, binaries, sizes (no run; any OS)
  pyi-doctor compare OLD.exe NEW.exe  size / module / risk changes between builds
  pyi-doctor smoke|scan|sign X.exe    start test | VirusTotal (VT_API_KEY) | signing;  explain KEY
  pyi-doctor mcp                      MCP server (stdio) with the same tools
PATH = entry .py, project folder or pyproject.toml; without [tool.pyi-doctor] settings are guessed.
build --json: 'actions' = [{kind, text, key, value, auto}]; apply key/value to [tool.pyi-doctor], rebuild.
Exit: 0 ok, 1 failed, 2 bad arguments. Full results: dist/release/report.json (read only if needed).
"""


def cmd_quickref(args: argparse.Namespace) -> int:
    print(QUICKREF, end="")
    return 0


def cmd_icon(args: argparse.Namespace) -> int:
    from .icon import to_ico

    print(to_ico(args.picture, args.output))
    return 0


def cmd_shortcut(args: argparse.Namespace) -> int:
    from .shortcut import create

    for path in create(Path(args.desktop) if args.desktop else None):
        print(f"created {path}")
    print("double-click it to open the pyi-doctor window")
    return 0


def cmd_gui(args: argparse.Namespace) -> int:
    from .gui import main as gui_main

    return gui_main([args.path] if args.path else [])


def make_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pyi-doctor",
        description="Build PyInstaller apps as portable exe + installer and check them for common problems.",
    )
    parser.add_argument("--version", action="version", version=f"pyi-doctor {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="run the full pipeline",
                       description="Build, test and check the app. Works without a config: the entry script, "
                                   "name, icon and window/console mode are guessed and printed.")
    _add_project_args(b, settings=True)
    b.add_argument("--onefile", action="store_true", help="also build a single-file exe")
    b.add_argument("--no-installer", action="store_true")
    b.add_argument("--no-inno-download", action="store_true",
                   help="do not download Inno Setup when it is not installed (installer step is skipped)")
    b.add_argument("--no-smoke", action="store_true")
    b.add_argument("--no-diagnose", action="store_true")
    b.add_argument("--no-defender", action="store_true", help="skip the Microsoft Defender scan")
    b.add_argument("--no-licenses", action="store_true")
    b.add_argument("--no-sbom", action="store_true")
    b.add_argument("--github-release", metavar="TAG", help="upload release files to this GitHub release (uses gh)")
    b.add_argument("--github-repo", metavar="OWNER/REPO")
    b.add_argument("--target", choices=["native", "win"], default="native",
                   help="'win' builds a Windows x64 exe from Linux/macOS (experimental, see README)")
    b.add_argument("-r", "--requirements", action="append", metavar="FILE",
                   help="requirements file for --target win (repeatable; added to 'requirements' from config)")
    b.add_argument("--python", metavar="X.Y[.Z]",
                   help="build with this Python version (the exe gets it): uses an installed one or downloads it "
                        "with uv, makes a build environment in the cache with PyInstaller and the app's packages, "
                        "e.g. --python 3.14, 3.15.2, 3.16.0a2")
    b.add_argument("--python-version", metavar="X.Y.Z",
                   help="--target win: embeddable Python release to use (must match this Python's X.Y)")
    b.add_argument("--open", action="store_true", help="open the release folder when done")
    b.add_argument("--no-python-switch", action="store_true",
                   help="on Python 3.16+ (newer than PyInstaller) build with this Python instead of 3.14")
    b.add_argument("--no-check", action="store_true", help="skip the quick checks before building")
    b.add_argument("--fix", action="store_true",
                   help="when the start test reports a module or bundled file that can be added automatically, "
                        "add it and rebuild (see --max-rounds, --write)")
    b.add_argument("--max-rounds", type=int, default=4, metavar="N", help="--fix: at most N builds (default: %(default)s)")
    b.add_argument("--write", action="store_true", help="--fix: save the added hidden_imports / add_data to pyproject.toml")
    b.add_argument("--sign", action="store_true",
                   help="sign the exe files and installer (experimental; see --sign-pfx / PYI_DOCTOR_SIGN_*)")
    _add_sign_args(b)
    b.add_argument("--virustotal", choices=["lookup", "upload"],
                   help="check the built files on VirusTotal (VT_API_KEY); 'upload' sends unknown files, "
                        "which VirusTotal shares with its partners")
    b.add_argument("--json", action="store_true",
                   help="print the result as JSON (steps, risk, actions with setting + value); log goes to stderr")
    b.add_argument("-q", "--quiet", action="store_true")
    _add_brief(b)
    b.set_defaults(func=cmd_build)

    c = sub.add_parser("check", help="check the environment and settings before building",
                       description="Quick checks (PyInstaller, venv, Inno Setup, entry script syntax, icon, app_id, "
                                   "...) with what to change. Exit code 1 when a problem would stop the build.")
    _add_project_args(c, settings=True)
    c.add_argument("--target", choices=["native", "win"], default="native")
    c.add_argument("--json", action="store_true")
    _add_brief(c)
    c.set_defaults(func=cmd_check)

    d = sub.add_parser("diagnose", help="score executables for antivirus false-positive risk factors")
    d.add_argument("files", nargs="+")
    d.add_argument("--no-defender", action="store_true")
    d.add_argument("--icon", action=argparse.BooleanOptionalAction, default=None,
                   help="whether a custom icon was set (--no-icon adds the default-icon factor; omit to skip it)")
    d.add_argument("--json", action="store_true")
    _add_brief(d)
    d.set_defaults(func=cmd_diagnose)

    s = sub.add_parser("smoke", help="start an executable in a temp folder with a reduced environment")
    s.add_argument("exe")
    s.add_argument("args", nargs=argparse.REMAINDER, help="arguments passed to the executable (after --)")
    s.add_argument("--timeout", type=float, default=15.0)
    s.add_argument("--expect-exit-code", type=int)
    s.add_argument("--no-isolate", action="store_true", help="run in place with the current environment")
    s.add_argument("--show", action="store_true", help="Windows: start the app normally instead of minimized")
    s.add_argument("--json", action="store_true")
    _add_brief(s)
    s.set_defaults(func=cmd_smoke)

    sc = sub.add_parser("scan", help="look up files on VirusTotal (hash only unless --upload)",
                        description="Needs a VirusTotal API key in VT_API_KEY. Without --upload only the SHA-256 "
                                    "hash is sent. Uploaded files are shared by VirusTotal with its partners. "
                                    "Results come from third-party engines and can change.")
    sc.add_argument("files", nargs="+")
    sc.add_argument("--upload", action="store_true", help="upload files VirusTotal does not know (max 32 MB)")
    sc.add_argument("--wait", type=float, default=300.0, metavar="SECONDS",
                    help="--upload: wait this long for the analysis (default: %(default)s; 0 = do not wait)")
    sc.add_argument("--fail-on-detection", action="store_true", help="exit 1 when any engine flags a file")
    sc.add_argument("--json", action="store_true")
    _add_brief(sc)
    sc.set_defaults(func=cmd_scan)

    sg = sub.add_parser("sign", help="sign exe files with Authenticode (signtool / osslsigncode, experimental)",
                        description="Windows: signtool with a .pfx, a certificate store thumbprint or Azure "
                                    "Artifact Signing. Linux/macOS: osslsigncode with a .pfx. The .pfx password "
                                    "is read from PYI_DOCTOR_SIGN_PASSWORD.")
    sg.add_argument("files", nargs="+")
    _add_sign_args(sg)
    sg.add_argument("--json", action="store_true")
    _add_brief(sg)
    sg.set_defaults(func=cmd_sign)

    i = sub.add_parser("iss", help="write the Inno Setup script only")
    _add_project_args(i)
    i.add_argument("--source", help="onedir folder to package (default: dist/portable/<name>)")
    i.set_defaults(func=cmd_iss)

    n = sub.add_parser("init", help="print (or --write) a [tool.pyi-doctor] block filled from the project folder",
                       description="Guesses entry script, name, icon, console mode, license and data folders, "
                                   "and adds a new fixed app_id.")
    n.add_argument("--config", default="pyproject.toml")
    n.add_argument("--entry", help="entry script (default: guessed)")
    n.add_argument("--write", action="store_true", help="add the block to the pyproject.toml (created if missing)")
    n.set_defaults(func=cmd_init)

    ins = sub.add_parser("inspect", help="list what a PyInstaller exe bundles (modules, binaries, sizes)",
                         description="Reads the archive inside the exe without running it; works for exe files "
                                     "built on any OS. For onedir builds also sizes the _internal folder.")
    ins.add_argument("files", nargs="+", help="exe file(s) or onedir folder(s)")
    ins.add_argument("--json", action="store_true")
    _add_brief(ins)
    ins.set_defaults(func=cmd_inspect)

    cmp_ = sub.add_parser("compare", help="compare two builds (size, modules, binaries, risk score)")
    cmp_.add_argument("old")
    cmp_.add_argument("new")
    cmp_.add_argument("--json", action="store_true")
    _add_brief(cmp_)
    cmp_.set_defaults(func=cmd_compare)

    ex = sub.add_parser("explain", help="explain a risk factor, check or action key (no key: list them)")
    ex.add_argument("key", nargs="?")
    ex.set_defaults(func=cmd_explain)

    m = sub.add_parser("mcp", help="run as an MCP server on stdin/stdout (for AI agents)",
                       description="Model Context Protocol server with the tools check, build, diagnose, inspect, "
                                   "compare, smoke, scan and explain. Example client config: "
                                   '{"command": "pyi-doctor", "args": ["mcp"]}')
    m.set_defaults(func=cmd_mcp)

    q = sub.add_parser("quickref", help="print a short usage summary (meant for AI coding agents)")
    q.set_defaults(func=cmd_quickref)

    ic = sub.add_parser("icon", help="make an .ico from a picture (PNG without extra packages; JPG etc. with Pillow)")
    ic.add_argument("picture")
    ic.add_argument("-o", "--output", help="output .ico (default: next to the picture)")
    ic.set_defaults(func=cmd_icon)

    sc2 = sub.add_parser("shortcut", help="put a pyi-doctor shortcut on the desktop (opens the window)",
                         description="Windows: pyi-doctor.lnk on the desktop. Linux: app menu entry (+ desktop). "
                                     "macOS: pyi-doctor.command on the desktop. Current user only.")
    sc2.add_argument("--desktop", metavar="FOLDER", help="folder to put the shortcut in (default: the desktop)")
    sc2.set_defaults(func=cmd_shortcut)

    g = sub.add_parser("gui", help="open the desktop window (tkinter); also: pyi-doctor without arguments")
    g.add_argument("path", nargs="?", help="project folder, entry script or pyproject.toml to open")
    g.set_defaults(func=cmd_gui)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = make_parser()
    raw = sys.argv[1:] if argv is None else list(argv)
    if not raw:  # 'pyi-doctor' alone: open the window for people, print help for agents / no display
        from .shortcut import can_open_window
        from .summary import brief_default

        if not brief_default() and can_open_window():
            from .gui import main as gui_main

            return gui_main([])
        parser.print_help()
        print("\n(no window could be opened here; 'pyi-doctor gui' opens it on a desktop)", file=sys.stderr)
        return 0
    args = parser.parse_args(raw)
    args.raw_argv = raw
    if getattr(args, "args", None) and args.args[:1] == ["--"]:
        args.args = args.args[1:]
    try:
        return args.func(args)
    except PyiDoctorError as exc:
        if getattr(args, "json", False):
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        else:
            print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:  # pragma: no cover
        return 130


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
