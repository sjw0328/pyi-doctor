"""Short end-of-build summary with concrete next steps (shared by the CLI and the window)."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from .report import Report

_LABEL = {"ok": "OK", "warning": "WARN", "failed": "FAIL", "skipped": "SKIP"}
INNO_SETUP_URL = "https://jrsoftware.org/isdl.php"


def _size(path: Path) -> str:
    try:
        n = float(path.stat().st_size)
    except OSError:
        return ""
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return ""


def next_steps(report: Report, project=None) -> List[str]:
    """Things to do after this build, most important first (no duplicates).

    Text of :func:`pyi_doctor.actions.actions_for`, which also gives the
    setting and value for each change.
    """
    from .actions import actions_for

    return [a.text for a in actions_for(report, project)]


def error_lines(report: Report, n: int = 8) -> List[str]:
    """Last meaningful lines of PyInstaller's output when the build failed (errors first)."""
    port = report.step("portable")
    if not (port and port.status == "failed" and port.data.get("log_tail")):
        return []
    lines = [x.rstrip() for x in str(port.data["log_tail"]).splitlines() if x.strip()]
    keys = ("error", "exception", "traceback", "not found", "denied", "failed", "cannot", "invalid")
    hits = [i for i, x in enumerate(lines) if any(k in x.lower() for k in keys)]
    if hits:  # from a little before the first error line to the end
        lines = lines[max(0, hits[0] - 2):]
    return [x[:200] for x in lines[-n:]]


def summary_lines(report: Report, project=None, *, release_path: Optional[Path] = None) -> List[str]:
    """Step table, produced files and next steps, as plain text lines."""
    lines = ["", "=" * 60, f"Result: {'OK' if report.ok else 'FAILED'}"]
    for s in report.steps:
        msg = s.message.splitlines()[0] if s.message else ""
        if len(msg) > 90:
            msg = msg[:87] + "..."
        lines.append(f"  {_LABEL.get(s.status, s.status):4}  {s.name:<10} {msg}")
    err = error_lines(report)
    if err:
        lines.append("")
        lines.append("PyInstaller error (last lines):")
        lines += [f"  | {x}" for x in err]
    rel = release_path or (project.release_path if project is not None else None)
    rstep = report.step("release")
    if rel is not None and rstep and rstep.data.get("files"):
        lines.append("")
        lines.append(f"Files in {rel}:")
        for name in rstep.data["files"]:
            p = Path(rel) / name
            lines.append(f"  {name:<44} {_size(p)}".rstrip())
    tips = next_steps(report, project)
    if tips:
        lines.append("")
        lines.append("Next steps:")
        lines += [f"  - {t}" for t in tips[:8]]
    lines.append("=" * 60)
    return lines


# ------------------------------------------------------------------ brief mode
# Short output for AI coding agents and CI logs: only what needs action, one line each.
AGENT_ENV_VARS = ("AI_AGENT", "CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CURSOR_AGENT", "CODEX_SANDBOX", "GEMINI_CLI", "AIDER_MODEL")


def brief_default() -> bool:
    """``PYI_DOCTOR_BRIEF`` (1/0) if set; otherwise on when a known AI coding agent environment variable is set."""
    import os

    val = os.environ.get("PYI_DOCTOR_BRIEF")
    if val is not None and val.strip():
        return val.strip().lower() in {"1", "true", "yes", "on"}
    return any(os.environ.get(k) for k in AGENT_ENV_VARS)


def guessed_line(notes: List[str]) -> str:
    """``guessed: entry=main.py name=demo console=true`` from Project.detected notes."""
    parts = []
    for n in notes:
        key, _, rest = n.partition(" = ")
        val = rest.split("  (", 1)[0].strip().strip('"')
        parts.append(f"{key}={val}")
    return "guessed: " + " ".join(parts)


def brief_lines(report: Report, project=None) -> List[str]:
    """Build result in a few lines: non-OK steps, release folder, next steps."""
    ok = report.ok
    bad = [s for s in report.steps if s.status in ("failed", "warning")]
    out = [f"{'OK' if ok else 'FAILED'}: {len(report.steps)} steps, {len(bad)} need attention"]
    for s in bad:
        msg = (s.message.splitlines() or [""])[0][:120]
        out.append(f"{_LABEL[s.status]} {s.name}: {msg}")
    port = report.step("portable")
    if port and port.status == "failed" and port.data.get("log_tail"):
        tail = [x for x in str(port.data["log_tail"]).splitlines() if x.strip()][-5:]
        out += [f"  | {x[:160]}" for x in tail]
    rstep = report.step("release")
    if rstep and project is not None:
        out.append(f"release: {project.release_path} ({len(rstep.data.get('files') or [])} files)")
    tips = [t for t in next_steps(report, project) if not t.startswith("antivirus risk:") or not ok]
    out += [f"next: {t}" for t in tips[:5]]
    return out


def diagnosis_brief(r) -> str:
    keys = ",".join(f.key for f in r.factors) or "none"
    line = f"{r.path}: score {r.score}/100 {r.level}; factors {keys}"
    if r.defender.status in ("clean", "detected", "error"):
        line += f"; defender {r.defender.status}"
    return line


def brief_dict(r) -> dict:
    """Diagnosis without PE details, for compact JSON."""
    return {"path": r.path, "score": r.score, "level": r.level, "factors": [f.key for f in r.factors],
            "defender": r.defender.status}


def result_dict(report: Report, project=None, *, brief: bool = True, applied=None) -> dict:
    """Build result for ``pyi-doctor build --json`` and the MCP server.

    ``brief`` keeps only steps that need attention and drops step data.
    """
    from .actions import actions_for

    steps = [{"name": s.name, "status": s.status, "message": (s.message.splitlines() or [""])[0][:200]}
             for s in report.steps if not brief or s.status in ("failed", "warning")]
    out = {"ok": report.ok, "steps": steps}
    if brief:
        out["counts"] = {st: sum(1 for s in report.steps if s.status == st) for st in ("ok", "warning", "failed", "skipped")}
    port = report.step("portable")
    if port and port.status == "failed" and port.data.get("log_tail"):
        out["log_tail"] = [x[:200] for x in str(port.data["log_tail"]).splitlines() if x.strip()][-8:]
    out["artifacts"] = [{"kind": a["kind"], "path": a["path"]} for a in report.artifacts]
    diag = report.step("diagnose")
    if diag and diag.data.get("results"):
        out["risk"] = [{"file": Path(r["path"]).name, "score": r["score"], "level": r["level"],
                        "factors": [f["key"] for f in r["factors"]], "defender": r["defender"]["status"]}
                       for r in diag.data["results"]]
    if project is not None:
        out["release"] = str(project.release_path)
        out["report"] = str(project.release_path / "report.json")
    acts = actions_for(report, project)
    if brief and report.ok:
        acts = [a for a in acts if a.kind != "antivirus_risk"]
    out["actions"] = [a.to_dict() for a in acts]
    if applied:
        out["applied_fixes"] = [{"key": a.key, "value": a.value} for a in applied]
    return out
