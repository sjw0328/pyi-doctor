"""Python version support: PyInstaller minimum per Python, embeddable package choice, free-threaded guard."""

from __future__ import annotations

import sys
import zipfile

import pytest

from pyi_doctor.cross import fetch
from pyi_doctor.preflight import PYINSTALLER_MIN, environment_checks, pyinstaller_support


def test_pyinstaller_support_from_requires_python():
    assert pyinstaller_support("6.22.3", "<3.16,>=3.8", py=(3, 15)) is None
    msg = pyinstaller_support("6.20.0", "<3.15,>=3.8", py=(3, 15))
    assert msg and "not 3.15" in msg and "yet" not in msg
    msg = pyinstaller_support("6.22.3", "<3.16,>=3.8", py=(3, 16))
    assert msg and "no PyInstaller release supports this Python yet" in msg


def test_pyinstaller_support_from_table():
    assert pyinstaller_support("6.14.2", None, py=(3, 14))
    assert pyinstaller_support("6.15.0", None, py=(3, 14)) is None
    assert pyinstaller_support("6.20.0", None, py=(3, 15))
    assert pyinstaller_support("6.21.0", None, py=(3, 15)) is None
    assert pyinstaller_support("6.0.0", None, py=(3, 12)) is None
    assert pyinstaller_support(None, None, py=(3, 15)) is None
    assert sorted(PYINSTALLER_MIN) == [(3, 13), (3, 14), (3, 15)]


def test_installed_pyinstaller_fits_this_python():
    checks = {c.name: c for c in environment_checks()}
    if sys.version_info[:2] > max(PYINSTALLER_MIN):  # newer than any PyInstaller release (e.g. 3.16 alpha)
        assert checks["pyinstaller"].status == "warning", checks["pyinstaller"].message
    else:
        assert checks["pyinstaller"].status == "ok", checks["pyinstaller"].message


def test_prerelease_names(monkeypatch):
    assert fetch.is_prerelease("3.16.0a2") and fetch.is_prerelease("3.15.0rc3") and not fetch.is_prerelease("3.15.2")
    assert fetch.embed_urls("3.16.0a2") == [
        "https://www.python.org/ftp/python/3.16.0/python-3.16.0a2-embed-amd64.zip",
        "https://www.python.org/ftp/python/3.16.0/python-3.16.0a2-embeddable-amd64.zip",
    ]
    assert fetch.embed_urls("3.15.2")[0].endswith("/3.15.2/python-3.15.2-embed-amd64.zip")
    if sys.version_info.releaselevel != "final":
        assert fetch.embed_candidates(f"{sys.version_info.major}.{sys.version_info.minor}") == [fetch.running_version()]


def test_pyproject_markers_match_table():
    text = (fetch.Path(__file__).resolve().parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    for (major, minor), ver in PYINSTALLER_MIN.items():
        short = ".".join(ver.split(".")[:2])
        assert f'"pyinstaller>={short}; python_version' in text
    assert f'"Programming Language :: Python :: {max(PYINSTALLER_MIN)[0]}.{max(PYINSTALLER_MIN)[1]}"' in text


def test_free_threaded_blocks_cross_build(monkeypatch):
    import sysconfig

    real = sysconfig.get_config_var
    monkeypatch.setattr(sysconfig, "get_config_var", lambda k: 1 if k == "Py_GIL_DISABLED" else real(k))
    checks = [c for c in environment_checks(target="win") if c.name == "python"]
    assert any(c.status == "failed" and "free-threaded" in c.message for c in checks)


def _fake_embed(path, tag):
    with zipfile.ZipFile(path, "w") as zf:
        inner = path.with_name("inner.zip")
        with zipfile.ZipFile(inner, "w") as iz:
            iz.writestr("os.pyc", b"")
        zf.write(inner, f"python{tag}.zip")
        zf.writestr(f"python{tag}.dll", b"")
        inner.unlink()


def test_security_only_branches_use_last_binary_release(monkeypatch):
    monkeypatch.setattr(fetch, "embed_versions", lambda minor: pytest.fail("should not list python.org"))
    for minor, ver in fetch.LAST_WINDOWS_BINARY.items():
        assert fetch.embed_candidates(minor) == [ver]


def test_open_branch_tries_every_release(monkeypatch):
    many = [f"3.13.{n}" for n in range(30, 0, -1)]
    monkeypatch.setattr(fetch, "embed_versions", lambda minor: many)
    assert fetch.embed_candidates("3.13") == many  # no cut-off after a few source-only releases


@pytest.mark.skipif(sys.version_info.releaselevel != "final", reason="a prerelease uses only its own package")
def test_embed_python_prefers_newest_release_over_old_cache(tmp_path, monkeypatch):
    minor = f"{sys.version_info.major}.{sys.version_info.minor}"
    old = tmp_path / "embed" / f"{minor}.1" / "stdlib"
    old.mkdir(parents=True)
    newest, binary = f"{minor}.9", f"{minor}.7"
    monkeypatch.setattr(fetch, "embed_candidates", lambda m: [newest, f"{minor}.8", binary, f"{minor}.1"])
    monkeypatch.setattr(fetch, "_http_ok", lambda url: binary in url)

    def fake_download(url, dest, timeout=300):
        dest.parent.mkdir(parents=True, exist_ok=True)
        _fake_embed(dest, fetch.py_tag())
        return dest

    monkeypatch.setattr(fetch, "_download", fake_download)
    got = fetch.embed_python(cache=tmp_path)
    assert got.name == binary and (got / "stdlib" / "os.pyc").is_file()
    assert not list((tmp_path / "embed").glob("*.tmp")) and not list((tmp_path / "embed").glob("*.zip"))
    # second run: cached newest, no download
    monkeypatch.setattr(fetch, "_download", lambda *a, **k: pytest.fail("should use the cache"))
    assert fetch.embed_python(cache=tmp_path).name == binary


@pytest.mark.skipif(sys.version_info.releaselevel != "final", reason="a prerelease uses only its own package")
def test_embed_python_offline_uses_cache(tmp_path, monkeypatch):
    minor = f"{sys.version_info.major}.{sys.version_info.minor}"
    (tmp_path / "embed" / f"{minor}.4" / "stdlib").mkdir(parents=True)
    (tmp_path / "embed" / f"{minor}.10" / "stdlib").mkdir(parents=True)

    def offline(m):
        raise fetch.BuildError("cannot list")

    monkeypatch.setattr(fetch, "embed_candidates", offline)
    assert fetch.embed_python(cache=tmp_path).name == f"{minor}.10"


def test_embed_python_offline_without_cache_fails(tmp_path, monkeypatch):
    def offline(m):
        raise fetch.BuildError("cannot list")

    monkeypatch.setattr(fetch, "embed_candidates", offline)
    with pytest.raises(fetch.BuildError):
        fetch.embed_python(cache=tmp_path)


# ---------------------------------------------------------------- build --python (another Python version)

def test_parse_version():
    from pyi_doctor.errors import PyiDoctorError
    from pyi_doctor.pyswitch import parse_version

    assert parse_version("3.14") == "3.14"
    assert parse_version(" python3.15 ") == "3.15"
    assert parse_version("314") == "3.14"
    assert parse_version("3.16.0a2") == "3.16.0a2"
    assert parse_version("3.15.2") == "3.15.2"
    for bad in ("2.7", "3", "latest", "3.14; rm -rf /", "3.14.x"):
        with pytest.raises(PyiDoctorError):
            parse_version(bad)


def test_is_running():
    from pyi_doctor.pyswitch import is_running, running_version

    minor = f"{sys.version_info.major}.{sys.version_info.minor}"
    assert is_running(minor) and is_running(running_version())
    assert not is_running("3.8")


def test_strip_python_arg():
    from pyi_doctor.pyswitch import strip_python_arg

    assert strip_python_arg(["app.py", "--python", "3.14", "--onefile"]) == ["app.py", "--onefile"]
    assert strip_python_arg(["--python=3.14", "-q"]) == ["-q"]


def test_app_packages(tmp_path):
    from pyi_doctor import Project
    from pyi_doctor.pyswitch import app_packages

    (tmp_path / "helper.py").write_text("x = 1\n")
    (tmp_path / "main.py").write_text(
        "import os, json, helper\nimport requests\nfrom PIL import Image\n"
        "try:\n    import yaml\nexcept ImportError:\n    yaml = None\n")
    project = Project(entry="main.py", name="A", version="1.0.0", root=tmp_path)
    assert app_packages(project) == ["Pillow", "PyYAML", "requests"]


def test_cli_build_python_same_version_does_not_switch(monkeypatch, tmp_path):
    from pyi_doctor import cli, pyswitch

    monkeypatch.setattr(pyswitch, "run_build", lambda *a, **k: pytest.fail("should build in this Python"))
    (tmp_path / "main.py").write_text("print(1)\n")
    monkeypatch.chdir(tmp_path)
    minor = f"{sys.version_info.major}.{sys.version_info.minor}"
    import pyi_doctor.pipeline as pipeline

    class R:
        ok = True

    monkeypatch.setattr(pipeline, "build_all", lambda *a, **k: (_ for _ in ()).throw(SystemExit(7)))
    with pytest.raises(SystemExit) as exc:
        cli.main(["build", "--python", minor, "--no-check", "-q"])
    assert exc.value.code == 7


def test_cli_build_python_other_version_switches(monkeypatch, tmp_path):
    from pyi_doctor import cli, pyswitch

    seen = {}

    def fake(version, argv, project, **kw):
        seen.update(version=version, argv=list(argv), target=kw.get("target"))
        return 0

    monkeypatch.setattr(pyswitch, "run_build", fake)
    (tmp_path / "main.py").write_text("print(1)\n")
    monkeypatch.chdir(tmp_path)
    assert cli.main(["build", "--python", "3.8.20", "--onefile", "-q"]) == 0
    assert seen == {"version": "3.8.20", "argv": ["--onefile", "-q"], "target": "native"}


@pytest.mark.integration
@pytest.mark.skipif(sys.platform == "win32", reason="runs the built Linux binary")
def test_build_with_another_python(tmp_path):
    """Real switch: build with a Python version other than this one (uses/installs uv, downloads Python)."""
    import shutil
    import subprocess

    other = "3.13" if sys.version_info[:2] != (3, 13) else "3.12"
    if not (shutil.which("uv") or shutil.which(f"python{other}")):
        pytest.skip("needs uv or another Python on PATH (no download in the default test run)")
    from pyi_doctor import cli

    (tmp_path / "main.py").write_text("import sys\nprint('v=' + sys.version.split()[0])\n")
    code = cli.main(["build", str(tmp_path / "main.py"), "--python", other, "--no-installer", "--no-defender",
                     "--no-licenses", "--no-sbom", "-q"])
    assert code == 0
    exe = next(p for p in (tmp_path / "dist" / "portable").rglob("*") if p.is_file() and p.stat().st_mode & 0o111
               and p.parent.parent.name == "portable")
    out = subprocess.run([str(exe)], stdout=subprocess.PIPE, text=True, timeout=60).stdout
    assert out.startswith(f"v={other}.")
