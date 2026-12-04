"""Build, apply the automatic fixes, rebuild.

:func:`build_with_fixes` runs :func:`pyi_doctor.pipeline.build_all`; when the
start test reports a module or data file that can be added automatically
(``Action.auto``: an installed module for ``hidden_imports``, a file found in
the project folder for ``add_data``), it adds it to the project and builds
again, up to ``rounds`` builds. :func:`save_settings` writes the added entries
to ``[tool.pyi-doctor]`` in ``pyproject.toml``.

The fixes are heuristics; review them before a release.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from .actions import Action, actions_for
from .config import Project, _normalize_data
from .report import Report

Logger = Callable[[str], None]


def apply_action(project: Project, action: Action) -> bool:
    """Apply one automatic action to ``project``; ``False`` if it was already there or not applicable."""
    if action.key == "hidden_imports":
        if action.value in project.hidden_imports:
            return False
        project.hidden_imports.append(str(action.value))
        return True
    if action.key == "collect_all":
        if action.value in project.collect_all:
            return False
        project.collect_all.append(str(action.value))
        return True
    if action.key == "add_data":
        pair = _normalize_data([str(action.value)])[0]
        if pair in project.add_data:
            return False
        project.add_data.append(pair)
        return True
    return False


def build_with_fixes(project: Project, *, rounds: int = 4, log: Optional[Logger] = None,
                     **build_kwargs: Any) -> Tuple[Report, List[Action]]:
    """``(final report, applied actions)``. At most ``rounds`` builds (minimum 1)."""
    from .pipeline import build_all

    say = log or (lambda msg: None)
    applied: List[Action] = []
    report = None
    for n in range(1, max(1, rounds) + 1):
        if n > 1:
            say(f"--- fix round {n}: rebuilding with {len(applied)} fix(es) applied ---")
        report = build_all(project, log=log, **build_kwargs)
        new = [a for a in actions_for(report, project) if a.auto and apply_action(project, a)]
        for a in new:
            say(f"fix: {a.key} += {a.value!r}")
        applied += new
        if not new or n == max(1, rounds):
            break
    assert report is not None
    report.project["fixes"] = [a.to_dict() for a in applied]
    if applied:
        from .pipeline import _write_reports

        _write_reports(project, report)
    return report, applied


# ------------------------------------------------------------ pyproject.toml
def _toml_value(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_toml_value(x) for x in v) + "]"
    return json.dumps(str(v), ensure_ascii=False)


def _table_range(lines: List[str]) -> Optional[Tuple[int, int]]:
    start = None
    for i, line in enumerate(lines):
        s = line.strip()
        if start is None:
            if re.match(r"^\[\s*tool\s*\.\s*[\"']?pyi-doctor[\"']?\s*\]\s*(#.*)?$", s):
                start = i
        elif s.startswith("["):
            return start, i
    return (start, len(lines)) if start is not None else None


def _value_end(lines: List[str], i: int) -> int:
    """Index after the last line of the value that starts on line ``i`` (multi-line arrays)."""
    depth = 0
    for j in range(i, len(lines)):
        text = re.sub(r'"(?:\\.|[^"\\])*"|\'[^\']*\'', '""', lines[j]).split("#", 1)[0]
        depth += text.count("[") - text.count("]")
        if depth <= 0:
            return j + 1
    return len(lines)


def save_settings(pyproject, values: Dict[str, Any]) -> Path:
    """Set ``values`` in ``[tool.pyi-doctor]`` of ``pyproject`` (table created when missing).

    Lines of other keys, comments and other tables are kept. Each key in
    ``values`` is written as one line, replacing an existing value.
    """
    path = Path(pyproject)
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    lines = text.splitlines()
    rng = _table_range(lines)
    if rng is None:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append("[tool.pyi-doctor]")
        rng = (len(lines) - 1, len(lines))
    start, end = rng
    for key, value in values.items():
        new_line = f"{key} = {_toml_value(value)}"
        found = commented = None
        for i in range(start + 1, end):
            if re.match(rf"^\s*{re.escape(key)}\s*=", lines[i]):
                found = i
                break
            if commented is None and re.match(rf"^\s*#\s*{re.escape(key)}\s*=", lines[i]):
                commented = i
        if found is None and commented is not None:
            lines[commented] = new_line  # replaces the template hint, e.g. '# hidden_imports = []'
        elif found is not None:
            stop = _value_end(lines, found)
            lines[found:stop] = [new_line]
            end -= (stop - found) - 1
        else:
            ins = end
            while ins > start + 1 and not lines[ins - 1].strip():
                ins -= 1
            lines.insert(ins, new_line)
            end += 1
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    from .config import _load_toml

    _load_toml(path)  # raises ConfigError if the result is not valid TOML
    return path


def fix_values(project: Project, applied: List[Action]) -> Dict[str, Any]:
    """The full ``hidden_imports`` / ``add_data`` lists to save after ``applied``."""
    keys = {a.key for a in applied}
    out: Dict[str, Any] = {}
    if "hidden_imports" in keys:
        out["hidden_imports"] = list(project.hidden_imports)
    if "add_data" in keys:
        out["add_data"] = [f"{src}={dest}" for src, dest in project.add_data]
    if "collect_all" in keys:
        out["collect_all"] = list(project.collect_all)
    return out


def save_fixes(project: Project, applied: List[Action], pyproject=None) -> Path:
    """Write the fixes in ``applied`` to ``pyproject`` (default: the project's ``pyproject.toml``).

    Without a ``[tool.pyi-doctor]`` table the guessed settings are written first
    (as ``pyi-doctor init --write`` does), so they are not lost.
    """
    from .cli import init_text
    from .config import _load_toml

    cfg = Path(pyproject) if pyproject is not None else Path(project.root) / "pyproject.toml"
    if not (cfg.is_file() and "pyi-doctor" in _load_toml(cfg).get("tool", {})):
        text = cfg.read_text(encoding="utf-8") if cfg.is_file() else ""
        sep = "" if not text or text.endswith("\n\n") else ("\n" if text.endswith("\n") else "\n\n")
        cfg.write_text(text + sep + init_text(cfg.resolve(), entry=str(project.entry_path)), encoding="utf-8")
    return save_settings(cfg, fix_values(project, applied))
