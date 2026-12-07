"""Download and cache the Windows pieces used by the cross build.

* python.org Windows embeddable package (``python3XY.dll``, stdlib ``.pyc``
  and ``.pyd`` files) for the same Python minor version as the build machine.
* The ``win_amd64`` PyInstaller wheel of the installed PyInstaller version
  (Windows bootloaders and loader scripts).
* ``win_amd64`` / pure-Python wheels of the app's requirements.

Downloads go to ``$PYI_DOCTOR_CACHE`` or ``~/.cache/pyi-doctor``. Files come
from python.org and PyPI over HTTPS; no further signature check is done.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable, List, Optional, Sequence

from .._proc import tail
from ..errors import BuildError, CrossBuildUnsupported, ToolNotFoundError

Logger = Callable[[str], None]
PY_FTP = "https://www.python.org/ftp/python/"
PLATFORM = "win_amd64"


def cache_dir(override: Optional[Path] = None) -> Path:
    if override:
        return Path(override)
    env = os.environ.get("PYI_DOCTOR_CACHE")
    if env:
        return Path(env)
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "pyi-doctor"


def py_tag() -> str:
    return f"{sys.version_info.major}{sys.version_info.minor}"


def _http_ok(url: str, timeout: float = 30) -> bool:
    req = urllib.request.Request(url, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError):
        return False


def _download(url: str, dest: Path, timeout: float = 300) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp, open(tmp, "wb") as fh:
            shutil.copyfileobj(resp, fh)
    except (urllib.error.URLError, OSError) as exc:
        tmp.unlink(missing_ok=True)
        raise BuildError(f"download failed: {url}: {exc}") from exc
    tmp.replace(dest)
    return dest


# Last python.org release of each security-only branch that shipped Windows
# binaries (security-only releases are source-only). Tried before listing
# python.org, so these branches need no probing of newer, source-only folders.
LAST_WINDOWS_BINARY = {
    "3.9": "3.9.13",
    "3.10": "3.10.11",
    "3.11": "3.11.9",
    "3.12": "3.12.10",
}


def _vkey(v: str) -> List[int]:
    return [int(x) for x in v.split(".")]


def running_version() -> str:
    """This interpreter's version as python.org names it: ``3.15.2``, ``3.16.0a2``, ``3.16.0rc1``."""
    v = sys.version_info
    base = f"{v.major}.{v.minor}.{v.micro}"
    if v.releaselevel == "final":
        return base
    tag = {"alpha": "a", "beta": "b", "candidate": "rc"}.get(v.releaselevel, v.releaselevel)
    return f"{base}{tag}{v.serial}"


def is_prerelease(ver: str) -> bool:
    return bool(re.search(r"\d(a|b|rc)\d+$", ver))


def embed_urls(ver: str) -> List[str]:
    """Download URLs to try for the amd64 embeddable package of ``ver``.

    Python 3.16 renamed ``-embed-amd64.zip`` to ``-embeddable-amd64.zip``
    (3.15 ships both); prereleases live in the folder of their final version.
    """
    folder = re.match(r"\d+\.\d+\.\d+", ver).group(0)
    base = f"{PY_FTP}{folder}/python-{ver}"
    return [f"{base}-embed-amd64.zip", f"{base}-embeddable-amd64.zip"]


def embed_versions(minor: str) -> List[str]:
    """Patch releases of ``minor`` (e.g. ``"3.13"``) listed on python.org, newest first."""
    try:
        with urllib.request.urlopen(PY_FTP, timeout=60) as resp:
            html = resp.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as exc:
        raise BuildError(f"cannot list {PY_FTP}: {exc}") from exc
    found = set(re.findall(r'href="(' + re.escape(minor) + r'\.\d+)/"', html))
    return sorted(found, key=_vkey, reverse=True)


def embed_candidates(minor: str) -> List[str]:
    """Patch releases to try for ``minor``, newest first.

    A security-only branch with a known last binary release gets only that
    release. Otherwise every listed release is returned (newest first), so
    a run of source-only security releases does not hide the last release
    with a Windows embeddable package.
    """
    if minor == f"{sys.version_info.major}.{sys.version_info.minor}" and sys.version_info.releaselevel != "final":
        # Bytecode can change between alphas/betas: only the same prerelease matches.
        return [running_version()]
    pinned = LAST_WINDOWS_BINARY.get(minor)
    if pinned:
        return [pinned]
    return embed_versions(minor)


def _local_embeds(root: Path, minor: str) -> List[str]:
    return sorted((p.name for p in root.glob(minor + ".*")
                   if re.fullmatch(re.escape(minor) + r"\.\d+", p.name) and (p / "stdlib").is_dir()),
                  key=_vkey, reverse=True)


def embed_python(version: Optional[str] = None, *, cache: Optional[Path] = None, log: Optional[Logger] = None) -> Path:
    """Return a folder with the extracted embeddable package and ``stdlib/`` (its zip, extracted).

    ``version`` must match the build machine's Python minor version, because
    the app's bytecode is compiled by the build machine's interpreter. Without
    ``version`` the newest patch release of that minor version that has a
    Windows embeddable package is used; a cached copy is reused when it is
    that release, or when python.org cannot be reached.
    """
    say = log or (lambda m: None)
    minor = f"{sys.version_info.major}.{sys.version_info.minor}"
    if version and not (version == minor or version.startswith(minor + ".")):
        raise CrossBuildUnsupported(
            [f"python_version {version} differs from the build Python {minor}; run pyi-doctor with that Python version"]
        )
    root = cache_dir(cache) / "embed"
    local = _local_embeds(root, minor) if root.is_dir() else []
    if sys.version_info.releaselevel != "final":
        local = [running_version()] if (root / running_version() / "stdlib").is_dir() else []
        if version and version != running_version():
            raise CrossBuildUnsupported(
                [f"python_version {version} differs from the build Python {running_version()} (a prerelease); "
                 "a prerelease needs its own embeddable package"])
    if version and version.count(".") == 2:
        candidates = [version]
    else:
        try:
            candidates = embed_candidates(minor)
        except BuildError:
            if local:
                say(f"python.org not reachable; using cached Windows embeddable Python {local[0]}")
                return root / local[0]
            raise
    for ver in candidates:
        folder = root / ver
        if (folder / "stdlib").is_dir():
            return folder
        url = next((u for u in embed_urls(ver) if _http_ok(u)), None)
        if not url:
            continue  # security-only releases ship no Windows binaries
        say(f"Downloading Windows embeddable Python {ver} ...")
        tag = f"{os.getpid()}"
        archive = _download(url, root / f"python-{ver}-embed-amd64.{tag}.zip")
        tmp = root / f"{ver}.{tag}.tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        try:
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(tmp)
            stdzip = tmp / f"python{py_tag()}.zip"
            if not stdzip.is_file():
                raise BuildError(f"{archive.name}: python{py_tag()}.zip not found inside")
            with zipfile.ZipFile(stdzip) as zf:
                zf.extractall(tmp / "stdlib")
            if not (folder / "stdlib").is_dir():  # another process may have finished first
                shutil.rmtree(folder, ignore_errors=True)
                tmp.replace(folder)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            archive.unlink(missing_ok=True)
        return folder
    if local:
        say(f"no newer Windows embeddable package found; using cached Python {local[0]}")
        return root / local[0]
    raise BuildError(f"no Windows embeddable package found on python.org for Python {minor}")


def _pip(args: Sequence[str], *, cwd: Path, windows_markers: bool = True, timeout: float = 1800) -> subprocess.CompletedProcess:
    import importlib.util

    from .._env import ensure_pip

    if importlib.util.find_spec("pip") is None and not ensure_pip():
        raise ToolNotFoundError(
            "the cross build downloads Windows wheels with pip, which is not installed in this environment "
            "(python -m ensurepip, or uv pip install pip)"
        )
    script = Path(__file__).with_name("_pip_windows.py")
    cmd = [sys.executable, str(script), *args] if windows_markers else [sys.executable, "-m", "pip", *args]
    try:
        return subprocess.run(cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
                              text=True, encoding="utf-8", errors="replace")
    except FileNotFoundError as exc:  # pragma: no cover
        raise ToolNotFoundError(f"cannot run pip: {exc}") from exc


def pyinstaller_windows(*, cache: Optional[Path] = None, log: Optional[Logger] = None) -> Path:
    """Extract the ``win_amd64`` wheel of the installed PyInstaller version; return its ``PyInstaller`` folder."""
    from ..portable import pyinstaller_version

    say = log or (lambda m: None)
    ver = pyinstaller_version()
    if not ver:
        from .._env import ensure_pyinstaller

        problem = ensure_pyinstaller(say)
        ver = pyinstaller_version()
        if problem or not ver:
            raise ToolNotFoundError(problem or "PyInstaller is not installed in this Python environment")
    folder = cache_dir(cache) / "pyinstaller-win" / ver
    if (folder / "PyInstaller" / "bootloader" / "Windows-64bit-intel" / "run.exe").is_file():
        return folder / "PyInstaller"
    say(f"Downloading PyInstaller {ver} Windows wheel ...")
    dl = folder.parent / f"{ver}.{os.getpid()}.download"
    shutil.rmtree(dl, ignore_errors=True)
    dl.mkdir(parents=True)
    proc = _pip(["download", f"pyinstaller=={ver}", "--no-deps", "--only-binary=:all:", "--platform", PLATFORM,
                 "--ignore-requires-python",  # py3-none wheel; refused on Pythons newer than PyInstaller (3.16)
                 "--dest", str(dl), "--quiet", "--disable-pip-version-check"], cwd=dl, windows_markers=False)
    wheels = list(dl.glob("*.whl"))
    if proc.returncode != 0 or not wheels:
        raise BuildError(f"could not download the PyInstaller {ver} win_amd64 wheel", tail(proc.stdout or ""))
    tmp = folder.parent / f"{ver}.{os.getpid()}.tmp"
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        with zipfile.ZipFile(wheels[0]) as zf:
            zf.extractall(tmp)
        if not (folder / "PyInstaller" / "bootloader" / "Windows-64bit-intel" / "run.exe").is_file():
            shutil.rmtree(folder, ignore_errors=True)
            tmp.replace(folder)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.rmtree(dl, ignore_errors=True)
    return folder / "PyInstaller"


_NO_DIST_RX = re.compile(r"No matching distribution found for ([^\s]+)")
_NO_VER_RX = re.compile(r"Could not find a version that satisfies the requirement ([^\s]+)")


def download_wheels(requirements: Sequence[str], dest: Path, *, log: Optional[Logger] = None) -> List[Path]:
    """Download Windows wheels for ``requirements`` (with dependencies) into ``dest``."""
    say = log or (lambda m: None)
    dest.mkdir(parents=True, exist_ok=True)
    if not requirements:
        return []
    say(f"Downloading win_amd64 wheels for {len(requirements)} requirement(s) ...")
    tag = py_tag()
    args = ["download", "--only-binary=:all:", "--platform", PLATFORM, "--python-version", tag,
            "--implementation", "cp", "--abi", f"cp{tag}", "--abi", "abi3", "--abi", "none",
            "--dest", str(dest), "--disable-pip-version-check", "--progress-bar", "off", *requirements]
    proc = _pip(args, cwd=dest)
    out = proc.stdout or ""
    if proc.returncode != 0:
        missing = _NO_DIST_RX.findall(out) or _NO_VER_RX.findall(out)
        if missing:
            raise CrossBuildUnsupported(
                [f"no Windows (win_amd64) wheel for Python {sys.version_info.major}.{sys.version_info.minor} on PyPI: {m}"
                 for m in dict.fromkeys(missing)]
            )
        raise BuildError("pip download failed", tail(out))
    return sorted(dest.glob("*.whl"))


def install_wheels(wheels: Sequence[Path], site: Path) -> None:
    """Unpack wheels into ``site`` like an installer would (purelib/platlib only)."""
    site.mkdir(parents=True, exist_ok=True)
    for whl in wheels:
        with zipfile.ZipFile(whl) as zf:
            for info in zf.infolist():
                name = info.filename
                if info.is_dir():
                    continue
                parts = name.split("/")
                if len(parts) > 2 and parts[0].endswith(".data"):
                    if parts[1] in ("purelib", "platlib"):
                        rel = "/".join(parts[2:])
                    else:
                        continue  # scripts/headers/data: not part of an importable package
                else:
                    rel = name
                target = (site / rel).resolve()
                if site.resolve() not in target.parents:
                    raise BuildError(f"{whl.name}: unsafe path in wheel: {name}")
                target.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
