"""Read what a PyInstaller build contains, without running or importing it.

Pure standard library, works on any OS and for exe files built on any OS
(Windows PE, Linux ELF, macOS Mach-O all use the same appended archive):

* the CArchive (PKG) appended to the executable: entry scripts, binaries,
  data files, runtime options, Python version and Python library name;
* the PYZ archive inside it: the list of bundled Python modules (read with
  :mod:`marshal`; only the table of contents, never the code objects);
* for onedir builds, the ``_internal`` folder next to the exe: size by
  top-level package or file.

The result is informational. Archive layouts of PyInstaller versions other
than 4.x-6.x may not be read; :func:`inspect` then sets ``readable=False``.
"""

from __future__ import annotations

import marshal
import os
import struct
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

COOKIE_MAGIC = b"MEI\014\013\012\013\016"
_COOKIE_FORMAT = "!8sIIII64s"
_COOKIE_LEN = struct.calcsize(_COOKIE_FORMAT)
_TOC_ENTRY_FORMAT = "!IIIIBc"
_TOC_ENTRY_LEN = struct.calcsize(_TOC_ENTRY_FORMAT)
_PYZ_MAGIC = b"PYZ\0"

TYPECODES = {
    "m": "module", "M": "module", "s": "script", "z": "pyz", "Z": "pyz", "b": "binary",
    "x": "data", "o": "option", "d": "dependency", "n": "symlink", "l": "splash",
}

# Modules that legitimate apps use, but that are also common in malicious Python
# tools (keyboard hooks, browser credential access, screen capture). Their
# presence is one of the things heuristic and machine-learning scanners may weigh.
SENSITIVE_MODULES: Dict[str, str] = {
    "pynput": "keyboard/mouse hooks",
    "keyboard": "global keyboard hooks",
    "pyHook": "global keyboard hooks",
    "pyWinhook": "global keyboard hooks",
    "browser_cookie3": "reads browser cookies",
    "win32crypt": "Windows DPAPI (often used to read saved browser passwords)",
    "mss": "screen capture",
    "pyscreenshot": "screen capture",
    "PIL.ImageGrab": "screen capture",
    "pymem": "reads/writes other processes' memory",
    "discord_webhook": "sends data to Discord webhooks",
}

# Large packages that are often bundled by accident (pulled in by an import
# in an optional code path); hint only.
HEAVY_HINTS: Dict[str, str] = {
    "torch": "PyTorch",
    "tensorflow": "TensorFlow",
    "scipy": "SciPy",
    "pandas": "pandas",
    "matplotlib": "Matplotlib",
    "PyQt5": "Qt (PyQt5)",
    "PyQt6": "Qt (PyQt6)",
    "PySide6": "Qt (PySide6)",
    "PySide2": "Qt (PySide2)",
    "cv2": "OpenCV",
    "numpy": "NumPy",
    "IPython": "IPython",
    "notebook": "Jupyter",
    "tkinter": "Tcl/Tk",
    "_tcl_data": "Tcl/Tk",
}


@dataclass
class Entry:
    name: str
    typecode: str
    compressed: int
    size: int

    @property
    def kind(self) -> str:
        return TYPECODES.get(self.typecode, self.typecode)


@dataclass
class Group:
    name: str
    size: int
    files: int


@dataclass
class Bundle:
    path: str
    readable: bool = False
    layout: str = "unknown"  # onedir | onefile | unknown
    python: str = ""  # e.g. "3.13"
    pylib: str = ""  # python313.dll, libpython3.13.so, ...
    package_size: int = 0  # bytes of the appended archive
    scripts: List[str] = field(default_factory=list)
    options: List[str] = field(default_factory=list)
    modules: List[str] = field(default_factory=list)  # PYZ module names
    binaries: List[str] = field(default_factory=list)  # in the exe (onefile) or in _internal (onedir)
    datas: List[str] = field(default_factory=list)
    largest: List[Group] = field(default_factory=list)
    total_size: int = 0  # exe + _internal (onedir) or exe (onefile), bytes
    file_count: int = 0
    sensitive: Dict[str, str] = field(default_factory=dict)  # module -> why it can matter
    heavy: List[str] = field(default_factory=list)  # hints like "numpy (NumPy) 24.1 MB"
    notes: List[str] = field(default_factory=list)

    @property
    def top_level_modules(self) -> List[str]:
        return sorted({m.split(".", 1)[0] for m in self.modules})

    def to_dict(self) -> dict:
        d = asdict(self)
        d["top_level_modules"] = self.top_level_modules
        return d

    def brief_dict(self) -> dict:
        """Without the long name lists (for AI agents)."""
        return {
            "path": self.path, "readable": self.readable, "layout": self.layout, "python": self.python,
            "scripts": self.scripts, "modules": len(self.modules), "binaries": len(self.binaries),
            "datas": len(self.datas), "total_size": self.total_size,
            "largest": [f"{g.name} {human_size(g.size)}" for g in self.largest[:5]],
            "sensitive": sorted(self.sensitive), "heavy": self.heavy,
        }


def human_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return ""


# ------------------------------------------------------------------ CArchive
def _find_cookie(fh, size: int) -> int:
    """File offset of the CArchive cookie, or -1. Searches the last 64 KB (signature data may follow it)."""
    window = min(size, 1 << 16)
    fh.seek(size - window)
    tail = fh.read(window)
    idx = tail.rfind(COOKIE_MAGIC)
    if idx == -1 or idx + _COOKIE_LEN > len(tail):
        # A large signature block can push the cookie further back.
        window = min(size, 1 << 22)
        fh.seek(size - window)
        tail = fh.read(window)
        idx = tail.rfind(COOKIE_MAGIC)
        if idx == -1 or idx + _COOKIE_LEN > len(tail):
            return -1
    return size - window + idx


def read_carchive(path) -> Tuple[List[Entry], Dict[str, object]]:
    """``(entries, info)`` of the archive appended to ``path``. Raises ``ValueError`` if none is found."""
    p = Path(path)
    size = p.stat().st_size
    with open(p, "rb") as fh:
        pos = _find_cookie(fh, size)
        if pos < 0:
            raise ValueError("no PyInstaller archive found")
        fh.seek(pos)
        magic, length, toc_off, toc_len, pyvers, pylib = struct.unpack(_COOKIE_FORMAT, fh.read(_COOKIE_LEN))
        start = pos + _COOKIE_LEN - length
        if length < _COOKIE_LEN or start < 0 or toc_off + toc_len > length:
            raise ValueError("archive cookie points outside the file")
        fh.seek(start + toc_off)
        toc = fh.read(toc_len)
    entries: List[Entry] = []
    off = 0
    while off + _TOC_ENTRY_LEN <= len(toc):
        elen, _doff, clen, ulen, _flag, typ = struct.unpack_from(_TOC_ENTRY_FORMAT, toc, off)
        if elen < _TOC_ENTRY_LEN or off + elen > len(toc):
            break
        raw = toc[off + _TOC_ENTRY_LEN: off + elen].rstrip(b"\0")
        entries.append(Entry(raw.decode("utf-8", "replace"), typ.decode("latin-1"), clen, ulen))
        off += elen
    ver = f"{pyvers // 100}.{pyvers % 100}" if pyvers >= 100 else ""
    info = {"python": ver, "pylib": pylib.rstrip(b"\0").decode("latin-1", "replace"), "package_size": length,
            "start": start}
    # Data offsets are needed to read the PYZ; keep them in a side table.
    info["_offsets"] = _offsets(p, start, toc)
    return entries, info


def _offsets(path: Path, start: int, toc: bytes) -> Dict[str, Tuple[int, int, int, int]]:
    out: Dict[str, Tuple[int, int, int, int]] = {}
    off = 0
    while off + _TOC_ENTRY_LEN <= len(toc):
        elen, doff, clen, ulen, flag, _typ = struct.unpack_from(_TOC_ENTRY_FORMAT, toc, off)
        if elen < _TOC_ENTRY_LEN or off + elen > len(toc):
            break
        name = toc[off + _TOC_ENTRY_LEN: off + elen].rstrip(b"\0").decode("utf-8", "replace")
        out[name] = (start + doff, clen, ulen, flag)
        off += elen
    return out


def read_pyz_names(path, offset: int, length: int) -> List[str]:
    """Module names in a PYZ archive stored at ``offset`` (uncompressed) in ``path``."""
    with open(path, "rb") as fh:
        fh.seek(offset)
        head = fh.read(12)
        if len(head) < 12 or head[:4] != _PYZ_MAGIC:
            raise ValueError("PYZ header not found")
        (toc_off,) = struct.unpack("!i", head[8:12])
        if not 12 <= toc_off < length:
            raise ValueError("PYZ table of contents outside the archive")
        fh.seek(offset + toc_off)
        data = fh.read(length - toc_off)
    toc = marshal.loads(data)  # list (PyInstaller 5/6) or dict (older) of name -> (type, pos, len)
    names = list(toc.keys()) if isinstance(toc, dict) else [t[0] for t in toc]
    return sorted(str(n) for n in names)


# ------------------------------------------------------------------ inspect
def _group_name(rel: str) -> str:
    rel = rel.replace("\\", "/")
    head = rel.split("/", 1)[0]
    if "/" not in rel:
        return head
    return head + "/"


def _groups(items: Iterable[Tuple[str, int]]) -> List[Group]:
    acc: Dict[str, List[int]] = {}
    for rel, size in items:
        g = acc.setdefault(_group_name(rel), [0, 0])
        g[0] += size
        g[1] += 1
    groups = [Group(k, v[0], v[1]) for k, v in acc.items()]
    groups.sort(key=lambda g: (-g.size, g.name))
    return groups


def _onedir_files(exe: Path) -> List[Tuple[str, int]]:
    internal = exe.parent / "_internal"
    out = []
    for root, _dirs, files in os.walk(internal):
        for f in files:
            fp = Path(root) / f
            try:
                out.append((fp.relative_to(internal).as_posix(), fp.stat().st_size))
            except OSError:
                continue
    return out


def _sensitive(modules: Iterable[str], files: Iterable[str]) -> Dict[str, str]:
    found: Dict[str, str] = {}
    mods = set(modules)
    tops = {m.split(".", 1)[0] for m in mods}
    stems = set()
    for f in files:
        base = f.replace("\\", "/").rsplit("/", 1)[-1]
        stems.add(base.split(".", 1)[0])
        stems.add(f.replace("\\", "/").split("/", 1)[0])
    for name, why in SENSITIVE_MODULES.items():
        if name in mods or ("." not in name and (name in tops or name in stems)):
            found[name] = why
    return found


def inspect(exe) -> Bundle:
    """Read the contents of a PyInstaller executable (onefile or the exe of an onedir build)."""
    exe = Path(exe)
    b = Bundle(path=str(exe))
    onedir = (exe.parent / "_internal").is_dir()
    try:
        entries, info = read_carchive(exe)
    except (OSError, ValueError, struct.error) as exc:
        b.notes.append(f"archive not readable: {exc}")
        return b
    b.readable = True
    b.python, b.pylib, b.package_size = str(info["python"]), str(info["pylib"]), int(info["package_size"])
    offsets = info["_offsets"]
    in_exe: List[Tuple[str, int]] = []
    for e in entries:
        kind = e.kind
        if kind == "script" and not e.name.startswith("pyiboot") and not e.name.startswith("pyi_rth_"):
            b.scripts.append(e.name)
        elif kind == "option":
            b.options.append(e.name)
        elif kind == "binary":
            b.binaries.append(e.name.replace("\\", "/"))
            in_exe.append((e.name, e.size))
        elif kind in ("data", "dependency", "symlink"):
            b.datas.append(e.name.replace("\\", "/"))
            in_exe.append((e.name, e.size))
        elif kind == "pyz":
            off, clen, _ulen, flag = offsets.get(e.name, (0, 0, 0, 1))
            if flag:
                b.notes.append("PYZ archive is compressed inside the package; module list not read")
                continue
            try:
                b.modules = read_pyz_names(exe, off, clen)
            except (OSError, ValueError, EOFError, TypeError, IndexError) as exc:
                b.notes.append(f"PYZ module list not readable: {exc}")
            in_exe.append((e.name, e.size))
    has_files_inside = bool(b.binaries or b.datas)
    if onedir:
        b.layout = "onedir"
        files = _onedir_files(exe)
        b.binaries = sorted(set(b.binaries) | {r for r, _ in files if _is_binary(r)})
        b.datas = sorted(set(b.datas) | {r for r, _ in files if not _is_binary(r)})
        b.largest = _groups(files)[:15]
        b.total_size = exe.stat().st_size + sum(s for _, s in files)
        b.file_count = 1 + len(files)
    else:
        b.layout = "onefile" if has_files_inside else "unknown"
        b.largest = _groups(in_exe)[:15]
        b.total_size = exe.stat().st_size
        b.file_count = 1
        if not has_files_inside:
            b.notes.append("no _internal folder next to the exe and no files inside it; "
                           "for an onedir build, inspect the exe inside its folder")
    b.sensitive = _sensitive(b.modules, b.binaries + b.datas)
    tops = set(b.top_level_modules)
    sizes = {g.name.rstrip("/"): g.size for g in _groups(_onedir_files(exe) if onedir else in_exe)}
    for name, label in HEAVY_HINTS.items():
        if name in tops or name in sizes:
            sz = sizes.get(name)
            b.heavy.append(f"{name} ({label})" + (f" {human_size(sz)}" if sz else ""))
    return b


def _is_binary(rel: str) -> bool:
    low = rel.lower()
    return low.endswith((".dll", ".pyd", ".so", ".dylib")) or ".so." in low


def bundle_lines(b: Bundle, *, brief: bool = False) -> List[str]:
    if not b.readable:
        return [f"{b.path}: " + ("; ".join(b.notes) or "not readable")]
    if brief:
        big = ", ".join(f"{g.name} {human_size(g.size)}" for g in b.largest[:3])
        line = (f"{b.path}: {b.layout}, Python {b.python or '?'}, {len(b.modules)} modules, "
                f"{len(b.binaries)} binaries, {len(b.datas)} data files, {human_size(b.total_size)}; largest {big or '-'}")
        out = [line]
        if b.sensitive:
            out.append("sensitive modules: " + ", ".join(sorted(b.sensitive)))
        return out
    out = [
        f"{b.path}",
        f"  layout: {b.layout}, Python {b.python or '?'} ({b.pylib or '?'}), "
        f"total {human_size(b.total_size)} in {b.file_count} file(s)",
        f"  entry scripts: {', '.join(b.scripts) or '-'}",
        f"  modules: {len(b.modules)} ({len(b.top_level_modules)} top-level), binaries: {len(b.binaries)}, "
        f"data files: {len(b.datas)}",
    ]
    if b.options:
        out.append(f"  runtime options: {', '.join(b.options)}")
    if b.largest:
        out.append("  largest:")
        out += [f"    {g.name:<40} {human_size(g.size):>9}  ({g.files} files)" for g in b.largest[:10]]
    if b.heavy:
        out.append("  large packages (exclude them if the app does not use them): " + ", ".join(b.heavy))
    if b.sensitive:
        out.append("  modules also common in malicious tools (scanners may weigh them):")
        out += [f"    {k}: {v}" for k, v in sorted(b.sensitive.items())]
    out += [f"  note: {n}" for n in b.notes]
    return out


# ------------------------------------------------------------------ compare
def compare(old, new) -> dict:
    """Differences between two builds (size, modules, binaries, risk score)."""
    from .antivirus import diagnose

    a, b = inspect(old), inspect(new)
    da, db = diagnose(Path(old), defender=False), diagnose(Path(new), defender=False)
    ma, mb = set(a.top_level_modules), set(b.top_level_modules)
    fa = {Path(x).name.lower() for x in a.binaries}
    fb = {Path(x).name.lower() for x in b.binaries}
    ka, kb = {f.key for f in da.factors}, {f.key for f in db.factors}
    return {
        "old": str(old), "new": str(new),
        "size": {"old": a.total_size, "new": b.total_size, "delta": b.total_size - a.total_size},
        "score": {"old": da.score, "new": db.score, "delta": db.score - da.score},
        "factors_added": sorted(kb - ka), "factors_removed": sorted(ka - kb),
        "modules_added": sorted(mb - ma), "modules_removed": sorted(ma - mb),
        "binaries_added": sorted(fb - fa), "binaries_removed": sorted(fa - fb),
        "sensitive_added": sorted(set(b.sensitive) - set(a.sensitive)),
        "python": {"old": a.python, "new": b.python},
        "layout": {"old": a.layout, "new": b.layout},
    }


def compare_lines(c: dict, *, brief: bool = False, limit: int = 15) -> List[str]:
    sz, sc = c["size"], c["score"]
    sign = "+" if sz["delta"] >= 0 else "-"
    out = [f"size: {human_size(sz['old'])} -> {human_size(sz['new'])} ({sign}{human_size(abs(sz['delta']))})",
           f"risk score: {sc['old']} -> {sc['new']} ({sc['delta']:+d})"]
    if c["python"]["old"] != c["python"]["new"]:
        out.append(f"python: {c['python']['old']} -> {c['python']['new']}")
    if c["layout"]["old"] != c["layout"]["new"]:
        out.append(f"layout: {c['layout']['old']} -> {c['layout']['new']}")
    for key, label in (("factors_added", "risk factors added"), ("factors_removed", "risk factors removed"),
                       ("sensitive_added", "sensitive modules added"),
                       ("modules_added", "modules added"), ("modules_removed", "modules removed"),
                       ("binaries_added", "binaries added"), ("binaries_removed", "binaries removed")):
        items = c[key]
        if not items:
            continue
        n = 5 if brief else limit
        more = f" (+{len(items) - n} more)" if len(items) > n else ""
        out.append(f"{label}: {', '.join(items[:n])}{more}")
    return out
