"""2.1.2: files in use while building (WinError 32), scripts on the desktop / in OneDrive."""

from pathlib import Path

import pytest

from pyi_doctor import easy, portable
from pyi_doctor.config import Project, in_synced_folder
from pyi_doctor.errors import BuildError
from pyi_doctor.report import Report, Step

LOCK_TAIL = ("    os.remove(base_library_zip)\n"
             "PermissionError: [WinError 32] The process cannot access the file because it is being used by "
             "another process: 'C:\\\\Users\\\\user\\\\Desktop\\\\build\\\\onedir\\\\app\\\\base_library.zip'")


def test_lock_detection():
    assert portable.is_lock_error(LOCK_TAIL)
    assert portable.is_lock_error("[WinError 32] 다른 프로세스가 파일을 사용 중이기 때문에")
    assert not portable.is_lock_error("ModuleNotFoundError: No module named 'cv2'")


def test_remove_path(tmp_path):
    d = tmp_path / "x"
    (d / "y").mkdir(parents=True)
    (d / "y" / "f.txt").write_text("1")
    assert portable.remove_path(d) and not d.exists()
    assert portable.remove_path(tmp_path / "missing")


def _project(tmp_path):
    (tmp_path / "main.py").write_text("print(1)\n")
    return Project(entry="main.py", name="App", root=tmp_path)


def test_build_retries_when_file_in_use(tmp_path, monkeypatch):
    p = _project(tmp_path)
    calls = []

    def fake_run(cmd, *, cwd, log_path, what, timeout=None):
        work = Path(cmd[cmd.index("--workpath") + 1])
        calls.append(work)
        if len(calls) == 1:
            raise BuildError("PyInstaller (onedir) failed with exit code 1", LOCK_TAIL, str(log_path))
        exe = portable.expected_exe(p, onefile=False)
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(b"MZ")
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text("ok")
        return "ok"

    monkeypatch.setattr(portable, "pyinstaller_available", lambda: True)
    monkeypatch.setattr(portable, "run_logged", fake_run)
    monkeypatch.setattr(portable.time, "sleep", lambda s: None)
    art = portable.build(p)
    assert len(calls) == 2 and art.path.is_file() and art.work == calls[-1]
    assert "retries for files in use" in (art.work / "pyinstaller.log").read_text()


def test_build_other_errors_not_retried(tmp_path, monkeypatch):
    p = _project(tmp_path)
    calls = []

    def fake_run(cmd, **kw):
        calls.append(1)
        raise BuildError("PyInstaller (onedir) failed with exit code 1", "SyntaxError: bad", "")

    monkeypatch.setattr(portable, "pyinstaller_available", lambda: True)
    monkeypatch.setattr(portable, "run_logged", fake_run)
    with pytest.raises(BuildError):
        portable.build(p)
    assert len(calls) == 1


def test_build_gives_up_after_retries(tmp_path, monkeypatch):
    p = _project(tmp_path)
    calls = []

    def fake_run(cmd, **kw):
        calls.append(1)
        raise BuildError("PyInstaller (onedir) failed with exit code 1", LOCK_TAIL, "")

    monkeypatch.setattr(portable, "pyinstaller_available", lambda: True)
    monkeypatch.setattr(portable, "run_logged", fake_run)
    monkeypatch.setattr(portable.time, "sleep", lambda s: None)
    with pytest.raises(BuildError, match="retries for files in use"):
        portable.build(p)
    assert len(calls) == portable.LOCK_RETRIES + 1


def test_fresh_work_when_locked(tmp_path, monkeypatch):
    (tmp_path / "onedir").mkdir()
    real = portable.remove_path
    monkeypatch.setattr(portable, "remove_path",
                        lambda path, **kw: False if Path(path).name == "onedir" else real(path, **kw))
    assert portable._fresh_work(tmp_path, "onedir") == tmp_path / "onedir-2"


def test_desktop_pyproject_and_onedrive(tmp_path, monkeypatch):
    monkeypatch.setenv("PYI_DOCTOR_CACHE", str(tmp_path / "cache"))
    desk = tmp_path / "Desktop"
    desk.mkdir()
    (desk / "tool.py").write_text("print(1)\n")
    (desk / "pyproject.toml").write_text('[tool.pyi-doctor]\nentry = "tool.py"\nname = "Tool"\n')
    p = Project.load(desk)
    assert p.output_path == (desk / "tool-pyi-doctor" / "dist").resolve()
    assert p.work_path.is_relative_to((tmp_path / "cache").resolve())

    od = tmp_path / "OneDrive - Company" / "Projects" / "app"
    od.mkdir(parents=True)
    (od / "main.py").write_text("print(1)\n")
    assert in_synced_folder(od)
    q = Project.load(od)
    assert q.output_path == (od / "dist").resolve()  # own folder: output stays
    assert q.work_path.is_relative_to((tmp_path / "cache").resolve())

    (od / "pyproject.toml").write_text('[tool.pyi-doctor]\nentry = "main.py"\nwork_dir = "build"\n')
    assert Project.load(od).work_path == (od / "build").resolve()  # set on purpose: kept

    plain = tmp_path / "proj"
    plain.mkdir()
    (plain / "main.py").write_text("print(1)\n")
    assert Project.load(plain).work_path == (plain / "build").resolve()


def test_easy_locked_hint():
    rep = Report(project={"name": "A", "version": "1"})
    rep.steps.append(Step("portable", "failed", "PyInstaller (onedir) failed with exit code 1 "
                                                "(after 3 retries for files in use)", 0.0, {"log_tail": LOCK_TAIL}))
    v = easy.result_view(rep, None, "ko")
    assert v["todo"][0].startswith("여러 번 다시 시도")


def test_smoke_cleanup_failure_does_not_raise(tmp_path, monkeypatch):
    """2.1.3: the temp copy still in use after the start test (WinError 5) is not an error."""
    import shutil as _sh
    import sys

    from pyi_doctor import smoke

    exe = tmp_path / "app"
    exe.write_text("#!/bin/sh\nexit 0\n")
    exe.chmod(0o755)
    monkeypatch.setattr(portable, "remove_path", lambda path, **kw: False)
    monkeypatch.setattr(portable, "stop_running_from", lambda folder: 0)
    if sys.platform == "win32":
        pytest.skip("shell script exe")
    r = smoke.run(exe, timeout=5)
    assert r.ok


def test_smoke_copy_failure_is_result(tmp_path, monkeypatch):
    from pyi_doctor import smoke

    exe = tmp_path / "app.exe"
    exe.write_bytes(b"MZ")

    def boom(*a, **k):
        raise PermissionError(5, "Access is denied")

    monkeypatch.setattr(smoke, "_stage", boom)
    r = smoke.run(exe)
    assert not r.ok and r.status == "error" and "Access is denied" in r.message


def test_freeze_support_hook_in_command(tmp_path):
    """2.1.4: every build gets the multiprocessing runtime hook (app reopening in a loop)."""
    p = _project(tmp_path)
    hook = portable.write_runtime_hook(tmp_path / "w")
    cmd = portable.build_command(p, onefile=False, runtime_hook=hook)
    assert cmd[cmd.index("--runtime-hook") + 1] == str(hook)
    assert "--multiprocessing-fork" in hook.read_text()
    compile(hook.read_text(), "hook", "exec")


def test_relaunch_lines(tmp_path):
    from pyi_doctor.autodetect import relaunch_lines

    app = tmp_path / "app.py"
    app.write_text("import subprocess, sys\nimport helper\n"
                   "subprocess.Popen([sys.executable, '-m', 'pip', 'install', 'x'])\n")
    (tmp_path / "helper.py").write_text("import os, sys\nos.execv(sys.executable, [sys.executable] + sys.argv)\n")
    assert relaunch_lines(app) == [("app.py", 3), ("helper.py", 2)]
    app.write_text("import subprocess, sys\nif not getattr(sys, 'frozen', False):\n"
                   "    subprocess.run([sys.executable, '-V'])\n")
    assert relaunch_lines(app) == []
    v = easy.result_view(Report(project={"name": "A", "version": "1"}),
                         Project(entry="app.py", name="A", root=tmp_path), "ko")
    assert v["todo"] == [] or "sys.executable" not in v["todo"][0]
    app.write_text("import subprocess, sys\nsubprocess.run([sys.executable, '-V'])\n")
    v = easy.result_view(Report(project={"name": "A", "version": "1"}),
                         Project(entry="app.py", name="A", root=tmp_path), "ko")
    assert v["todo"][0].startswith("스크립트가 sys.executable") and "app.py 2번째 줄" in v["todo"][0]


def test_natives(tmp_path, monkeypatch):
    """2.1.4: packages that load a DLL with ctypes / importlib.resources and have no PyInstaller hook."""
    import sys

    from pyi_doctor import natives

    site = tmp_path / "site"
    pkg = site / "fakemp" / "tasks" / "c"
    pkg.mkdir(parents=True)
    for d in (site / "fakemp", site / "fakemp" / "tasks", pkg):
        (d / "__init__.py").write_text("")
    (pkg / "libfakemp.dll").write_bytes(b"MZ")
    (site / "fakemp" / "tests").mkdir()
    (site / "fakemp" / "tests" / "skip.dll").write_bytes(b"MZ")
    monkeypatch.syspath_prepend(str(site))
    sys.modules.pop("fakemp", None)
    assert [p.name for p in natives.package_libraries("fakemp")] == ["libfakemp.dll"]
    assert not natives.has_hook("fakemp") and natives.has_hook("numpy")
    assert natives.auto_collect(["fakemp.tasks", "json", "numpy"]) == ["fakemp"]
    assert natives.auto_collect(["fakemp"], skip=["fakemp"]) == []
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    assert natives.missing_in_bundle(["fakemp"], bundle) == {"fakemp": ["libfakemp.dll"]}
    (bundle / "x").mkdir()
    (bundle / "x" / "libfakemp.dll").write_bytes(b"MZ")
    assert natives.missing_in_bundle(["fakemp"], bundle) == {}


def test_collect_all_in_command_and_fix(tmp_path):
    from pyi_doctor.actions import Action
    from pyi_doctor.fix import apply_action, fix_values

    p = _project(tmp_path)
    p.collect_all = ["a"]
    cmd = portable.build_command(p, onefile=False, collect=["b", "a"])
    assert [cmd[i + 1] for i, c in enumerate(cmd) if c == "--collect-all"] == ["a", "b"]
    act = Action("collect_all", "x", key="collect_all", value="c", auto=True)
    assert apply_action(p, act) and not apply_action(p, act)
    assert fix_values(p, [act]) == {"collect_all": ["a", "c"]}


def test_hook_defers_freeze_support(tmp_path):
    text = portable.write_runtime_hook(tmp_path, "app.py").read_text()
    assert "'app.py'" in text and "sys.setprofile" in text and "is_forking = lambda" in text
    compile(text, "hook", "exec")


def test_missing_optional(tmp_path):
    """2.1.6: packages imported inside try/except (used when present) that the build Python lacks."""
    app = tmp_path / "app.py"
    app.write_text("import json\nimport notinstalled_req\ntry:\n    import notinstalled_opt as o\nexcept ImportError:\n"
                   "    o = None\ntry:\n    import json as j2\n    from helper import x\nexcept Exception:\n    pass\n"
                   "def gui():\n    import notinstalled_inner\n")
    (tmp_path / "helper.py").write_text("x = 1\n")
    p = Project(entry="app.py", name="A", root=tmp_path)
    assert easy.missing_imports(p) == ["notinstalled_inner", "notinstalled_req"]
    assert easy.missing_optional(p) == ["notinstalled_opt"]
    v = easy.optional_view(["notinstalled_opt"], "ko")
    assert v["install"] == ["notinstalled_opt"] and "다시 누르면" in v["todo"][0]


def test_preflight_optional_warning(tmp_path):
    from pyi_doctor import preflight

    (tmp_path / "main.py").write_text("try:\n    import notinstalled_opt\nexcept ImportError:\n    pass\n")
    p = Project(entry="main.py", name="A", root=tmp_path)
    checks = {c.name: c for c in preflight.run_checks(p)}
    assert checks["optional_imports"].status == "warning" and "notinstalled_opt" in checks["optional_imports"].message
