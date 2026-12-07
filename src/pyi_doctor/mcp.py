"""Minimal Model Context Protocol (MCP) server on stdin/stdout: ``pyi-doctor mcp``.

No extra dependency: newline-delimited JSON-RPC 2.0 as in the MCP stdio
transport, with the ``tools`` capability only. Tools return the same compact
JSON as the command line's ``--brief --json`` output, so an agent reads a few
hundred characters per call.

Client configuration (Claude Code, Claude Desktop, Cursor and others)::

    {"mcpServers": {"pyi-doctor": {"command": "pyi-doctor", "args": ["mcp"]}}}

Relative paths in tool arguments are resolved against the server's working
folder. Build output and logs go to stderr; stdout carries only protocol
messages.
"""

from __future__ import annotations

import contextlib
import json
import sys
import traceback
from pathlib import Path
from typing import Any, Callable, Dict, Optional, TextIO

from . import __version__

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")

INSTRUCTIONS = (
    "pyi-doctor builds PyInstaller apps (portable exe + Inno Setup installer), start-tests them, scores antivirus "
    "false-positive risk factors and lists bundled licenses. Typical flow: check -> build (fix=true adds missing "
    "hidden imports / data files and rebuilds; write=true keeps them in pyproject.toml) -> read 'actions'. "
    "'path' is an entry .py, project folder or pyproject.toml (default: server working folder); settings are "
    "guessed when there is no [tool.pyi-doctor]. inspect/diagnose/compare read existing exe files; scan looks "
    "them up on VirusTotal."
)

_S = {"type": "string"}
_B = {"type": "boolean"}

TOOLS = [
    {
        "name": "check",
        "description": "Quick pre-build checks of settings and environment (seconds). Returns problems and "
                       "warnings with what to change; ok=false means build would stop.",
        "inputSchema": {"type": "object", "properties": {
            "path": {**_S, "description": "entry .py, project folder or pyproject.toml"},
            "target": {"type": "string", "enum": ["native", "win"]}}},
    },
    {
        "name": "build",
        "description": "Build exe (+ installer), start test, antivirus risk score, licenses -> dist/release. "
                       "Returns ok, steps needing attention, risk scores and 'actions' (kind, text, key, value). "
                       "Takes seconds to minutes.",
        "inputSchema": {"type": "object", "properties": {
            "path": {**_S, "description": "entry .py, project folder or pyproject.toml"},
            "target": {"type": "string", "enum": ["native", "win"],
                       "description": "'win' = Windows x64 exe from Linux/macOS (experimental)"},
            "onefile": {**_B, "description": "also build a single-file exe"},
            "installer": {**_B, "description": "build the installer (default true)"},
            "fix": {**_B, "description": "add missing hidden imports / data files reported by the start test and rebuild"},
            "max_rounds": {"type": "integer", "minimum": 1, "maximum": 10},
            "write": {**_B, "description": "with fix: save added settings to pyproject.toml"},
            "defender": {**_B, "description": "Microsoft Defender scan on Windows (default true)"},
            "requirements": {"type": "array", "items": _S,
                             "description": "target win: requirement strings or '-r file.txt'"},
            "python": {**_S, "description": "build with this Python version, e.g. '3.14' or '3.16.0a2' "
                                            "(installed or downloaded with uv; the exe gets this version). Default: this Python, or 3.14 "
                                            "when this Python is newer than every PyInstaller release (3.16+)"}}},
    },
    {
        "name": "diagnose",
        "description": "Antivirus false-positive risk factors of an exe (score, level, factor keys, notes).",
        "inputSchema": {"type": "object", "required": ["file"], "properties": {
            "file": _S, "icon": {**_B, "description": "whether a custom icon was set (false adds default_icon)"}}},
    },
    {
        "name": "inspect",
        "description": "What a PyInstaller exe bundles, read without running it: Python version, entry scripts, "
                       "module/binary/data counts, largest parts, large packages, sensitive modules.",
        "inputSchema": {"type": "object", "required": ["file"], "properties": {
            "file": _S, "full": {**_B, "description": "include full module/binary/data lists"}}},
    },
    {
        "name": "compare",
        "description": "Differences between two builds: size, risk score, factors, modules and binaries added/removed.",
        "inputSchema": {"type": "object", "required": ["old", "new"], "properties": {"old": _S, "new": _S}},
    },
    {
        "name": "smoke",
        "description": "Start an exe in a temp folder without the build machine's Python; reports missing "
                       "modules, files and DLL errors.",
        "inputSchema": {"type": "object", "required": ["file"], "properties": {
            "file": _S, "args": {"type": "array", "items": _S}, "timeout": {"type": "number"}}},
    },
    {
        "name": "scan",
        "description": "VirusTotal result for an exe (needs VT_API_KEY in the server environment). Sends only the "
                       "SHA-256 hash unless upload=true; only upload when the user agreed, because VirusTotal "
                       "shares uploaded files with its partners. Returns flagged/engines, detections, link.",
        "inputSchema": {"type": "object", "required": ["file"], "properties": {
            "file": _S, "upload": {**_B, "description": "upload when the hash is unknown (max 32 MB)"},
            "wait": {"type": "number", "description": "seconds to wait for an upload's analysis (default 120)"}}},
    },
    {
        "name": "explain",
        "description": "Meaning of a risk factor, action kind or check key; no key lists all keys.",
        "inputSchema": {"type": "object", "properties": {"key": _S}},
    },
]


def _project(args: Dict[str, Any]):
    from .config import Project

    return Project.load(args.get("path") or Path.cwd())


def _need_file(args: Dict[str, Any], key: str = "file") -> Path:
    from .errors import PyiDoctorError

    if not args.get(key):
        raise PyiDoctorError(f"'{key}' is required")
    p = Path(str(args[key])).expanduser()
    if not p.is_file():
        raise PyiDoctorError(f"{p} not found")
    return p


def tool_check(args: Dict[str, Any]) -> Dict[str, Any]:
    from . import preflight
    from .errors import PyiDoctorError

    project, err = None, None
    try:
        project = _project(args)
    except PyiDoctorError as exc:
        err = str(exc)
    checks = preflight.run_checks(project, target=args.get("target") or "native", load_error=err)
    out: Dict[str, Any] = {"ok": not any(c.status == "failed" for c in checks),
                           "problems": [c.to_dict() for c in checks if c.status in ("failed", "warning")]}
    if project is not None and project.detected:
        from .summary import guessed_line

        out["guessed"] = guessed_line(project.detected)
    return out


def tool_build(args: Dict[str, Any]) -> Dict[str, Any]:
    from . import preflight
    from .summary import result_dict

    project = _project(args)
    target = args.get("target") or "native"
    if args.get("python"):
        from . import pyswitch

        version = pyswitch.parse_version(args["python"])
        if not pyswitch.is_running(version):
            return _build_other_python(version, project, args, target)
    else:
        from . import pyswitch

        auto = pyswitch.auto_version()
        if auto:
            return _build_other_python(auto, project, args, target)
    failed = [c.to_dict() for c in preflight.run_checks(project, target=target) if c.status == "failed"]
    if failed:
        return {"ok": False, "stopped": "check", "problems": failed}
    kwargs = dict(target=target, onefile=True if args.get("onefile") else None,
                  installer=args.get("installer", True), defender=args.get("defender", True), switch_python=False,
                  requirements=(list(project.requirements) + list(args["requirements"])) if args.get("requirements") else None)
    applied = []
    if args.get("fix"):
        from .fix import build_with_fixes

        report, applied = build_with_fixes(project, rounds=int(args.get("max_rounds") or 4), **kwargs)
    else:
        from .pipeline import build_all

        report = build_all(project, **kwargs)
    out = result_dict(report, project, brief=True, applied=applied)
    if project.detected:
        from .summary import guessed_line

        out["guessed"] = guessed_line(project.detected)
    if applied and args.get("write"):
        from .fix import save_fixes

        out["saved_to"] = str(save_fixes(project, applied))
    return out


def _build_other_python(version: str, project, args: Dict[str, Any], target: str) -> Dict[str, Any]:
    from . import pyswitch

    argv = [str(Path(args.get("path") or Path.cwd()).resolve()), "--json", "--brief", "--target", target]
    if args.get("onefile"):
        argv.append("--onefile")
    if args.get("installer") is False:
        argv.append("--no-installer")
    if args.get("defender") is False:
        argv.append("--no-defender")
    if args.get("fix"):
        argv += ["--fix", "--max-rounds", str(int(args.get("max_rounds") or 4))] + (["--write"] if args.get("write") else [])
    files = []
    for r in args.get("requirements") or []:
        if str(r).startswith("-r"):
            files.append(Path(str(r)[2:].strip()))
    code, out = pyswitch.run_build(version, argv, project, target=target, requirement_files=files, capture=True)
    try:
        data = json.loads(out.strip().splitlines()[-1]) if out.strip() else {}
    except (ValueError, IndexError):
        data = {}
    if not isinstance(data, dict) or not data:
        data = {"ok": False, "error": f"build with Python {version} failed (exit code {code})"}
    data["python"] = version
    return data


def tool_diagnose(args: Dict[str, Any]) -> Dict[str, Any]:
    from .antivirus import diagnose
    from .summary import brief_dict

    r = diagnose(_need_file(args), icon_configured=args.get("icon"), defender=False)
    out = brief_dict(r)
    out["advice"] = {f.key: f.advice for f in r.factors}
    out["notes"] = r.notes
    return out


def tool_inspect(args: Dict[str, Any]) -> Dict[str, Any]:
    from . import bundle

    b = bundle.inspect(_need_file(args))
    return b.to_dict() if args.get("full") else b.brief_dict()


def tool_compare(args: Dict[str, Any]) -> Dict[str, Any]:
    from . import bundle

    return bundle.compare(_need_file(args, "old"), _need_file(args, "new"))


def tool_smoke(args: Dict[str, Any]) -> Dict[str, Any]:
    from . import smoke

    r = smoke.run(_need_file(args), args=[str(a) for a in args.get("args") or []],
                  timeout=float(args.get("timeout") or 15))
    d = {k: v for k, v in r.to_dict().items() if v not in ([], "", None)}
    if "output_tail" in d:
        d["output_tail"] = "\n".join(d["output_tail"].splitlines()[-10:])
    return d


def tool_scan(args: Dict[str, Any]) -> Dict[str, Any]:
    from . import virustotal as vt

    r = vt.scan(_need_file(args), upload=bool(args.get("upload")), wait=float(args.get("wait") or 120))
    out = r.brief_dict()
    if r.detections:
        out["contacts"] = {d.engine: d.contact for d in r.detections}
    return out


def tool_explain(args: Dict[str, Any]) -> Dict[str, Any]:
    from .explain import explain, topics

    key = args.get("key")
    if not key:
        return {"keys": "\n".join(topics())}
    text = explain(str(key))
    return {"key": key, "text": text} if text else {"error": f"unknown key {key!r}"}


HANDLERS: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {
    "check": tool_check, "build": tool_build, "diagnose": tool_diagnose, "inspect": tool_inspect,
    "compare": tool_compare, "smoke": tool_smoke, "scan": tool_scan, "explain": tool_explain,
}


def call_tool(name: str, arguments: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """MCP ``tools/call`` result for ``name``."""
    from .errors import PyiDoctorError

    handler = HANDLERS.get(name)
    if handler is None:
        return {"content": [{"type": "text", "text": f"unknown tool {name!r}"}], "isError": True}
    try:
        with contextlib.redirect_stdout(sys.stderr):
            data = handler(dict(arguments or {}))
    except PyiDoctorError as exc:
        return {"content": [{"type": "text", "text": f"error: {exc}"}], "isError": True}
    except Exception as exc:  # report instead of crashing the server
        traceback.print_exc(file=sys.stderr)
        return {"content": [{"type": "text", "text": f"internal error: {type(exc).__name__}: {exc}"}], "isError": True}
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"), default=str)
    return {"content": [{"type": "text", "text": text}], "structuredContent": data,
            "isError": bool(name in ("build", "check", "smoke") and data.get("ok") is False)}


def handle(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Response for one JSON-RPC message (``None`` for notifications)."""
    method = msg.get("method")
    mid = msg.get("id")
    if mid is None:  # notification (initialized, cancelled, ...)
        return None
    params = msg.get("params") or {}
    if method == "initialize":
        requested = params.get("protocolVersion")
        version = requested if requested in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        result: Any = {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}},
                       "serverInfo": {"name": "pyi-doctor", "version": __version__}, "instructions": INSTRUCTIONS}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        result = call_tool(str(params.get("name")), params.get("arguments"))
    else:
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def serve(stdin: Optional[TextIO] = None, stdout: Optional[TextIO] = None) -> int:
    """Read requests from ``stdin`` until it closes; write responses to ``stdout``."""
    inp = stdin or sys.stdin
    out = stdout or sys.stdout
    for line in inp:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except ValueError:
            resp: Optional[Dict[str, Any]] = {"jsonrpc": "2.0", "id": None,
                                              "error": {"code": -32700, "message": "parse error"}}
        else:
            if isinstance(msg, list):  # batch (older protocol versions)
                resps = [r for r in (handle(m) for m in msg if isinstance(m, dict)) if r is not None]
                if resps:
                    out.write(json.dumps(resps, ensure_ascii=False, default=str) + "\n")
                    out.flush()
                continue
            resp = handle(msg) if isinstance(msg, dict) else {
                "jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
        if resp is not None:
            out.write(json.dumps(resp, ensure_ascii=False, default=str) + "\n")
            out.flush()
    return 0
