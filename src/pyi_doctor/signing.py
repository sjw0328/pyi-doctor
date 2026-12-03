"""Authenticode signing of built exe files (experimental): ``pyi-doctor sign``.

Wraps existing tools; pyi-doctor does not provide certificates.

- Windows: ``signtool.exe`` from the Windows SDK, with a .pfx file
  (``pfx``), a certificate in the Windows certificate store (``thumbprint``)
  or Azure Artifact Signing / Trusted Signing (``dlib`` + ``metadata``).
- Linux/macOS: ``osslsigncode`` with a .pfx file (for ``--target win`` builds).

The .pfx password is read from ``PYI_DOCTOR_SIGN_PASSWORD`` (never from a
command-line option). It is passed to signtool as ``/p`` (visible to other
processes of the same machine while signtool runs) and to osslsigncode through
a temporary file; it is removed from logged commands.

Settings can come from the environment: ``PYI_DOCTOR_SIGN_PFX``,
``PYI_DOCTOR_SIGN_THUMBPRINT``, ``PYI_DOCTOR_SIGN_DLIB``,
``PYI_DOCTOR_SIGN_METADATA``, ``PYI_DOCTOR_SIGN_TIMESTAMP``.

Signing changes the file; check the result (``pyi-doctor diagnose``) and test
the signed files before you publish them.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable, List, Optional

from .errors import PyiDoctorError, ToolNotFoundError

DEFAULT_TIMESTAMP = "http://timestamp.digicert.com"
AZURE_TIMESTAMP = "http://timestamp.acs.microsoft.com"
PASSWORD_ENV = "PYI_DOCTOR_SIGN_PASSWORD"


@dataclass
class SignConfig:
    pfx: Optional[str] = None
    thumbprint: Optional[str] = None
    dlib: Optional[str] = None  # Azure.CodeSigning.Dlib.dll
    metadata: Optional[str] = None  # metadata.json for the dlib
    timestamp_url: Optional[str] = None
    tool: Optional[str] = None  # path to signtool / osslsigncode

    @classmethod
    def from_env(cls, **overrides) -> "SignConfig":
        env = os.environ
        cfg = cls(pfx=env.get("PYI_DOCTOR_SIGN_PFX") or None,
                  thumbprint=env.get("PYI_DOCTOR_SIGN_THUMBPRINT") or None,
                  dlib=env.get("PYI_DOCTOR_SIGN_DLIB") or None,
                  metadata=env.get("PYI_DOCTOR_SIGN_METADATA") or None,
                  timestamp_url=env.get("PYI_DOCTOR_SIGN_TIMESTAMP") or None)
        for k, v in overrides.items():
            if v is not None:
                setattr(cfg, k, v)
        return cfg

    @property
    def method(self) -> Optional[str]:
        if self.dlib or self.metadata:
            return "azure"
        if self.pfx:
            return "pfx"
        if self.thumbprint:
            return "thumbprint"
        return None

    def validate(self) -> None:
        m = self.method
        if m is None:
            raise PyiDoctorError("signing needs a certificate: --sign-pfx FILE, --sign-thumbprint SHA1 "
                                 "or --sign-dlib DLL with --sign-metadata JSON (or PYI_DOCTOR_SIGN_* variables)")
        if m == "azure" and not (self.dlib and self.metadata):
            raise PyiDoctorError("Azure signing needs both the dlib (Azure.CodeSigning.Dlib.dll) and metadata.json")
        for f in (self.pfx, self.dlib, self.metadata):
            if f and not Path(f).is_file():
                raise PyiDoctorError(f"{f} not found")

    def to_dict(self) -> dict:
        d = {k: v for k, v in asdict(self).items() if v}
        d["method"] = self.method
        return d


@dataclass
class SignResult:
    path: str
    ok: bool
    message: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def _win_kits_signtool() -> Optional[Path]:
    roots = [os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles")]
    found: List[Path] = []
    for r in filter(None, roots):
        base = Path(r) / "Windows Kits" / "10" / "bin"
        if base.is_dir():
            found += [p for p in base.glob("*/x64/signtool.exe") if p.is_file()]
            if (base / "x64" / "signtool.exe").is_file():
                found.append(base / "x64" / "signtool.exe")

    def key(p: Path):
        try:
            return tuple(int(x) for x in p.parent.parent.name.split("."))
        except ValueError:
            return (0,)
    return max(found, key=key) if found else None


def find_tool(cfg: Optional[SignConfig] = None, *, platform: str = sys.platform) -> Optional[Path]:
    """signtool on Windows, osslsigncode elsewhere (``None`` if not found)."""
    if cfg is not None and cfg.tool:
        return Path(cfg.tool)
    if platform == "win32":
        w = shutil.which("signtool")
        return Path(w) if w else _win_kits_signtool()
    w = shutil.which("osslsigncode")
    return Path(w) if w else None


def is_osslsigncode(tool: Path) -> bool:
    return "osslsigncode" in tool.name.lower()


def _ts(cfg: SignConfig, default: str) -> Optional[str]:
    """Timestamp URL; ``"none"`` turns timestamping off (signatures then expire with the certificate)."""
    url = cfg.timestamp_url or default
    return None if url.lower() == "none" else url


def signtool_command(tool: Path, cfg: SignConfig, files: List[Path], password: Optional[str] = None) -> List[str]:
    cmd = [str(tool), "sign", "/fd", "SHA256"] + (["/td", "SHA256"] if _ts(cfg, DEFAULT_TIMESTAMP) else [])
    m = cfg.method
    if m == "azure":
        ts = _ts(cfg, AZURE_TIMESTAMP)
        cmd += (["/tr", ts] if ts else []) + ["/dlib", str(cfg.dlib), "/dmdf", str(cfg.metadata)]
    else:
        ts = _ts(cfg, DEFAULT_TIMESTAMP)
        cmd += ["/tr", ts] if ts else []
        if m == "pfx":
            cmd += ["/f", str(cfg.pfx)]
            if password:
                cmd += ["/p", password]
        else:
            cmd += ["/sha1", str(cfg.thumbprint)]
    return cmd + [str(f) for f in files]


def osslsigncode_command(tool: Path, cfg: SignConfig, src: Path, out: Path, pass_file: Optional[Path] = None) -> List[str]:
    if cfg.method != "pfx":
        raise PyiDoctorError("osslsigncode (Linux/macOS) supports only a .pfx file; sign on Windows for the "
                             "certificate store or Azure signing")
    cmd = [str(tool), "sign", "-pkcs12", str(cfg.pfx)]
    if pass_file is not None:
        cmd += ["-readpass", str(pass_file)]
    ts = _ts(cfg, DEFAULT_TIMESTAMP)
    return cmd + ["-h", "sha256"] + (["-ts", ts] if ts else []) + ["-in", str(src), "-out", str(out)]


def redact(cmd: List[str], password: Optional[str]) -> List[str]:
    return ["***" if password and c == password else c for c in cmd]


def _run(cmd: List[str], timeout: float) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)


def _verify(path: Path) -> bool:
    from . import pe

    try:
        return pe.parse(path).signed
    except pe.NotAPEFile:
        return False


def sign(files: Iterable, cfg: Optional[SignConfig] = None, *, timeout: float = 300.0,
         runner=_run, platform: str = sys.platform) -> List[SignResult]:
    """Sign ``files`` in place; one :class:`SignResult` per file.

    Raises :class:`PyiDoctorError` for missing settings and
    :class:`ToolNotFoundError` when no signing tool is found.
    """
    cfg = cfg or SignConfig.from_env()
    cfg.validate()
    paths = [Path(f) for f in files]
    for p in paths:
        if not p.is_file():
            raise PyiDoctorError(f"{p} not found")
    tool = find_tool(cfg, platform=platform)
    if tool is None:
        hint = ("install the Windows SDK (signtool.exe)" if platform == "win32"
                else "install osslsigncode (apt install osslsigncode / brew install osslsigncode)")
        raise ToolNotFoundError(f"no signing tool found; {hint}")
    password = os.environ.get(PASSWORD_ENV) or None
    results: List[SignResult] = []
    if is_osslsigncode(tool):
        with tempfile.TemporaryDirectory(prefix="pyi-doctor-sign-") as tmp:
            pass_file = None
            if password:
                pass_file = Path(tmp) / "pass"
                fd = os.open(str(pass_file), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(password)
            for i, p in enumerate(paths):
                out = Path(tmp) / f"{i}-{p.name}"  # files from different folders can share a name
                proc = runner(osslsigncode_command(tool, cfg, p, out, pass_file), timeout)
                text = (proc.stdout or b"").decode("utf-8", "replace").strip()
                if proc.returncode == 0 and out.is_file() and _verify(out):
                    shutil.copyfile(out, p)
                    results.append(SignResult(str(p), True, "signed"))
                else:
                    results.append(SignResult(str(p), False, _last(text) or f"exit code {proc.returncode}"))
        return results
    proc = runner(signtool_command(tool, cfg, paths, password), timeout)
    text = (proc.stdout or b"").decode("utf-8", "replace")
    if password:
        text = text.replace(password, "***")
    for p in paths:
        ok = proc.returncode == 0 and _verify(p)
        msg = "signed" if ok else (_last(text) or f"signtool exit code {proc.returncode}")
        results.append(SignResult(str(p), ok, msg))
    return results


def _last(text: str) -> str:
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    errs = [x for x in lines if "error" in x.lower()]
    return (errs or lines or [""])[-1][:300]
