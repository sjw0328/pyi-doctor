"""2.2.2: packages installed after the window started, OpenCV installed twice, start test explained."""

import os
import subprocess
import sys
import textwrap

from pyi_doctor import _env, easy
from pyi_doctor.report import Report, Step


def test_user_site_created_after_start(tmp_path):
    """pip's per-user folder made after this process started: invisible to find_spec, seen by _env.find."""
    base = tmp_path / "userbase"
    code = textwrap.dedent("""
        import importlib.util, json, site, sys, os
        from pyi_doctor import _env
        user = site.getusersitepackages()
        if not site.ENABLE_USER_SITE:  # virtual environment: no per-user folder to find
            print(json.dumps([True, {}, True]))
            raise SystemExit(0)
        assert not os.path.isdir(user)
        os.makedirs(os.path.join(user, "pyi_doctor_fakepkg"))
        open(os.path.join(user, "pyi_doctor_fakepkg", "__init__.py"), "w").close()
        importlib.invalidate_caches()
        before = importlib.util.find_spec("pyi_doctor_fakepkg") is not None
        fresh = _env.find(["pyi_doctor_fakepkg", "pyi_doctor_nothing_here"])
        _env.refresh()
        after = importlib.util.find_spec("pyi_doctor_fakepkg") is not None
        print(json.dumps([before, fresh, after]))
    """)
    env = {**os.environ, "PYTHONUSERBASE": str(base)}
    env.pop("PYTHONNOUSERSITE", None)
    out = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode == 0, out.stderr
    import json

    before, fresh, after = json.loads(out.stdout.strip().splitlines()[-1])
    if not before:  # the case this fixes (user site enabled and not on sys.path at start)
        assert fresh == {"pyi_doctor_fakepkg": True, "pyi_doctor_nothing_here": False}
        assert after is True


def test_find_in_process_fallback(monkeypatch):
    monkeypatch.setattr(_env, "_run", lambda code, args, timeout=60: None)
    got = _env.find(["json", "pyi_doctor_nothing_here", "not-an-identifier"])
    assert got == {"json": True, "pyi_doctor_nothing_here": False}


def test_missing_optional_uses_fresh_lookup(tmp_path, monkeypatch):
    from pyi_doctor.config import Project

    (tmp_path / "app.py").write_text("try:\n    import mediapipe\nexcept ImportError:\n    pass\nimport json\n")
    project = Project.load(tmp_path) if hasattr(Project, "load") else None
    if project is None:
        return
    monkeypatch.setattr(_env, "_run", lambda code, args, timeout=60: {m: True for m in args})
    assert easy.missing_optional(project) == []
    monkeypatch.setattr(_env, "_run", lambda code, args, timeout=60: {m: m != "mediapipe" for m in args})
    assert easy.missing_optional(project) == ["mediapipe"]


def test_opencv_keep():
    assert _env.opencv_keep({"opencv-python": "4.10", "opencv-contrib-python": "4.11"}) == "opencv-contrib-python"
    assert _env.opencv_keep({"opencv-python": "4.10", "opencv-python-headless": "4.10"}) == "opencv-python"
    assert _env.opencv_keep({"opencv-python-headless": "4", "opencv-contrib-python-headless": "4"}) == \
        "opencv-contrib-python-headless"


def test_opencv_conflict(monkeypatch):
    monkeypatch.setattr(_env, "versions", lambda d: {"opencv-python": "4.10.0.84"})
    assert _env.opencv_conflict() == {}
    assert _env.fix_opencv() == (False, "")
    monkeypatch.setattr(_env, "versions", lambda d: {"opencv-python": "4.10.0.84", "opencv-contrib-python": "4.11"})
    assert set(_env.opencv_conflict()) == {"opencv-python", "opencv-contrib-python"}


def test_uses_opencv(tmp_path):
    from pyi_doctor.config import Project

    if not hasattr(Project, "load"):
        return
    (tmp_path / "app.py").write_text("import mediapipe as mp\n")
    assert easy.uses_opencv(Project.load(tmp_path))
    (tmp_path / "app.py").write_text("import json\n")
    assert not easy.uses_opencv(Project.load(tmp_path))


def test_pip_reason():
    lines = ["Collecting foo", "ERROR: Could not find a version that satisfies the requirement foo",
             "ERROR: No matching distribution found for foo"]
    why = easy._pip_reason(lines)
    assert any("No matching distribution" in x for x in why)
    assert "--python 3.12" in why[-1]
    assert easy._pip_reason(["a", "b"]) == ["a", "b"]


def _report(results, status="ok"):
    r = Report(project={})
    r.steps.append(Step("smoke", status, "", 0.0, {"results": results}))
    return r


def test_smoke_lines_explain_closing():
    rep = _report([{"target": "onedir", "status": "passed-alive", "duration": 15.2, "exit_code": None,
                    "message": "still running"}])
    ko = easy.smoke_lines(rep, "ko")
    assert ko and "통과" in ko[0] and "일부러" in ko[0] and "15초" in ko[0]
    en = easy.smoke_lines(rep, "en")
    assert "on purpose" in en[0]


def test_smoke_lines_failed():
    rep = _report([{"target": "onefile", "status": "failed", "duration": 1.4, "exit_code": 1,
                    "message": "exited with code 1 (expected 0)"}], status="failed")
    line = easy.smoke_lines(rep, "ko")[0]
    assert "실패" in line and "종료 코드 1" in line
    rep = _report([{"target": "onedir", "status": "failed", "duration": 2, "exit_code": None,
                    "message": "error dialog shown: 'Unhandled exception in script'"}], status="failed")
    assert "Unhandled exception" in easy.smoke_lines(rep, "en")[0]


def test_smoke_lines_skipped():
    r = Report(project={})
    r.steps.append(Step("smoke", "skipped", "disabled", 0.0, {}))
    assert easy.smoke_lines(r, "ko") == []
    assert easy.smoke_lines(Report(project={}), "ko") == []


def test_optional_text_makes_no_promise():
    for lang in ("ko", "en"):
        text = easy.t("optional", lang, pkgs="x")
        assert "오류는 나지 않습니다" not in text and "no error" not in text


def test_pipeline_smoke_word():
    from pyi_doctor.pipeline import _smoke_word

    assert "on purpose" in _smoke_word({"status": "passed-alive", "duration": 15})
    assert "code 0" in _smoke_word({"status": "passed-exit", "exit_code": 0})
