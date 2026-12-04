import pytest

from pyi_doctor import cli, gui
from pyi_doctor.errors import PyiDoctorError


def test_project_from_form_without_config(tmp_path):
    entry = tmp_path / "app" / "main.py"
    entry.parent.mkdir()
    entry.write_text("print('hi')\n")
    p = gui.project_from_form({"entry": str(entry), "name": "MyApp", "version": "2.0.0", "publisher": " Me ",
                               "icon": "", "console": True})
    assert p.root == entry.parent.resolve()
    assert p.entry_path == entry.resolve()
    assert (p.name, p.version, p.publisher, p.icon, p.console) == ("MyApp", "2.0.0", "Me", None, True)
    assert p.output_path == entry.parent.resolve() / "dist"
    p.check_files()


def test_project_from_form_requires_entry_and_name():
    with pytest.raises(PyiDoctorError):
        gui.project_from_form({"entry": "", "name": "X"})
    with pytest.raises(PyiDoctorError):
        gui.project_from_form({"entry": "main.py", "name": "  "})


def test_project_from_form_with_config_overrides(tmp_path):
    (tmp_path / "main.py").write_text("")
    cfg = tmp_path / "pyproject.toml"
    cfg.write_text('[project]\nname = "fromfile"\nversion = "1.2.3"\n\n[tool.pyi-doctor]\nentry = "main.py"\n'
                   'publisher = "Pub"\n')
    p = gui.project_from_form({"config": str(cfg), "name": "Override", "version": "", "publisher": ""})
    assert p.name == "Override"
    assert p.version == "1.2.3"
    assert p.publisher == "Pub"
    assert p.root == tmp_path.resolve()

    form = gui.form_from_project(p, str(cfg))
    assert form["entry"] == str((tmp_path / "main.py").resolve())
    assert form["name"] == "Override" and form["config"] == str(cfg)


def test_build_kwargs(tmp_path):
    (tmp_path / "main.py").write_text("")
    p = gui.project_from_form({"entry": str(tmp_path / "main.py"), "name": "A"})
    kw = gui.build_kwargs({"licenses": False, "onefile": True}, p)
    assert kw["onefile"] is True
    assert kw["licenses"] is False and kw["sbom_file"] is False
    assert kw["target"] == "native"
    assert "requirements" not in kw
    assert kw["defender"] is gui.IS_WINDOWS

    req = tmp_path / "requirements.txt"
    req.write_text("")
    kw = gui.build_kwargs({"target": "win", "requirements": str(req)}, p)
    assert kw["target"] == "win"
    assert kw["requirements"][-1] == f"-r {req.resolve()}"
    assert gui.build_kwargs({"target": "bogus"}, p)["target"] == "native"


def test_cli_has_gui_command():
    args = cli.make_parser().parse_args(["gui"])
    assert args.func is cli.cmd_gui


# ---------------------------------------------------------------- easy tab (2.1)
from pyi_doctor import easy  # noqa: E402
from pyi_doctor.actions import Action  # noqa: E402
from pyi_doctor.report import Report, Step  # noqa: E402


def test_easy_texts_complete():
    assert set(easy.TEXTS["en"]) == set(easy.TEXTS["ko"])
    assert set(easy.PLAIN["en"]) == set(easy.PLAIN["ko"])
    assert easy.t("install", "ko", pkgs="numpy").startswith("numpy")
    assert easy.t("unknown-key", "en") == "unknown-key"


def test_easy_default_lang(monkeypatch):
    monkeypatch.setenv("PYI_DOCTOR_LANG", "ko")
    assert easy.default_lang() == "ko"
    monkeypatch.setenv("PYI_DOCTOR_LANG", "en")
    assert easy.default_lang() == "en"


def test_easy_progress():
    done = []
    assert easy.progress_from_log("Building X ...", done) is None
    a = easy.progress_from_log("[OK     ] portable: /x", done)
    b = easy.progress_from_log("[SKIPPED] onefile: off", done)
    assert 0 < a < b < 1
    assert easy.progress_from_log("[OK     ] release: /r", done) == 1.0


def _report(ok=True, actions_steps=()):
    rep = Report(project={"name": "A", "version": "1"})
    rep.steps.append(Step("portable", "ok", "x", 0.0, {}))
    rep.steps.append(Step("diagnose", "ok", "x", 0.0, {"results": [
        {"path": "/d/A.exe", "score": 35, "level": "MEDIUM", "defender": {"status": "skipped"},
         "factors": [{"key": "onefile", "label": "l1", "weight": 20, "advice": "a1"},
                     {"key": "unsigned", "label": "l2", "weight": 15, "advice": "a2"}]}]}))
    rep.steps.append(Step("release", "ok", "r", 0.0, {"files": [
        "A-1-win64.exe", "A-1-portable-win64.zip", "A-1-setup.exe", "SHA256SUMS.txt", "report.md"]}))
    for s in actions_steps:
        rep.steps.append(s)
    return rep


def test_easy_result_view_ok():
    v = easy.result_view(_report(), None, "ko", [Action("add_hidden_import", "t", key="hidden_imports", value="x")])
    assert v["ok"] and v["title"] == easy.t("ok_title", "ko")
    assert [n for n, _ in v["files"]] == ["A-1-setup.exe", "A-1-portable-win64.zip", "A-1-win64.exe"]
    assert v["risk"] == easy.t("risk_medium", "ko")
    assert any("서명" in x for x in v["todo"]) and v["fixed"] == ["hidden_imports += x"]


def test_easy_result_view_missing_package():
    smoke = Step("smoke", "failed", "x", 0.0, {"results": [
        {"ok": False, "missing_modules": ["surely_not_installed_mod_xyz"], "missing_files": [], "dll_errors": []}]})
    v = easy.result_view(_report(actions_steps=[smoke]), None, "en")
    assert not v["ok"] and v["install"] == ["surely_not_installed_mod_xyz"]
    assert any("is missing on this computer" in x for x in v["todo"])


def test_easy_failed_checks_and_pip():
    from pyi_doctor.preflight import Check

    v = easy.failed_checks_view([Check("pyinstaller", "failed", "PyInstaller missing", "pip install pyinstaller")], "en")
    assert v["install"] == ["pyinstaller"] and "button" in v["todo"][0]
    assert set(easy.CHECK_PLAIN["en"]) == set(easy.CHECK_PLAIN["ko"])
    cmd = easy.pip_install_command(["numpy", "bad;rm -rf /", "opencv-python"])
    assert cmd[-2:] == ["numpy", "opencv-python"] and "bad;rm -rf /" not in cmd
    assert easy.pip_install(["$$$"])[0] is False


def test_easy_describe(tmp_path):
    from pyi_doctor.config import Project

    (tmp_path / "main.py").write_text("print(1)\n")
    lines = easy.describe(Project.load(tmp_path), "ko")
    assert "main.py" in lines[0] and easy.t("no_icon", "ko") in lines[1]


def test_gui_state_keeps_easy_keys(tmp_path, monkeypatch):
    monkeypatch.setenv("PYI_DOCTOR_GUI_STATE", str(tmp_path / "s.json"))
    gui.save_form_state({"easy_path": "/x/main.py", "lang": "ko", "easy_autofix": False, "junk": 1})
    st = gui.load_form_state()
    assert st == {"easy_path": "/x/main.py", "lang": "ko", "easy_autofix": False}


# ---------------------------------------------------------------- launching (2.1)
from pyi_doctor import shortcut  # noqa: E402


def test_no_args_prints_help_without_display(monkeypatch, capsys):
    monkeypatch.setattr(shortcut, "can_open_window", lambda: False)
    assert cli.main([]) == 0
    assert "usage: pyi-doctor" in capsys.readouterr().out


def test_no_args_opens_window(monkeypatch):
    import pyi_doctor.summary as summary

    opened = []
    monkeypatch.setattr(shortcut, "can_open_window", lambda: True)
    monkeypatch.setattr(summary, "brief_default", lambda: False)
    monkeypatch.setattr(gui, "main", lambda argv=None: opened.append(argv) or 0)
    assert cli.main([]) == 0 and opened == [[]]


def test_no_args_agent_gets_help(monkeypatch, capsys):
    import pyi_doctor.summary as summary

    monkeypatch.setattr(shortcut, "can_open_window", lambda: True)
    monkeypatch.setattr(summary, "brief_default", lambda: True)
    monkeypatch.setattr(gui, "main", lambda argv=None: pytest.fail("window opened for an agent"))
    assert cli.main([]) == 0 and "usage" in capsys.readouterr().out


def test_shortcut_linux(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    desk = tmp_path / "Desktop"
    desk.mkdir()
    paths = shortcut.create(desk, platform="linux")
    assert [p.name for p in paths] == ["pyi-doctor.desktop", "pyi-doctor.desktop"]
    text = paths[0].read_text()
    assert "Exec=" in text and "Terminal=false" in text
    assert cli.main(["shortcut", "--desktop", str(desk)]) == 0 and "created" in capsys.readouterr().out


def test_shortcut_mac(tmp_path):
    f = shortcut.create(tmp_path, platform="darwin")[0]
    assert f.name == "pyi-doctor.command" and f.read_text().startswith("#!/bin/sh")
    import sys

    assert sys.platform == "win32" or f.stat().st_mode & 0o100  # no exec bit on Windows


def test_shortcut_windows_script():
    from pathlib import Path

    s = shortcut.windows_script(Path("C:/Users/O'Neil/Desktop/pyi-doctor.lnk"), ["C:/Py/pythonw.exe", "-m", "pyi_doctor.gui"])
    assert "O''Neil" in s and "$s.Arguments='-m pyi_doctor.gui'" in s and s.endswith("$s.Save()")


def test_gui_command_exists():
    cmd = shortcut.gui_command()
    assert cmd and (cmd[0].endswith(("pyi-doctor-gui", "pyi-doctor-gui.exe")) or cmd[1:] == ["-m", "pyi_doctor.gui"])


# ---------------------------------------------------------------- icon + easy settings (2.1)
import struct  # noqa: E402
import zlib  # noqa: E402

from pyi_doctor import icon as icon_mod  # noqa: E402
from pyi_doctor.preflight import ico_sizes  # noqa: E402


def _png(w, h):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    raw = b"".join(b"\0" + b"\0\0\0\xff" * w for _ in range(h))
    return (icon_mod.PNG_SIG + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def test_png_to_ico_without_pillow(tmp_path, monkeypatch):
    monkeypatch.setattr(icon_mod, "_pillow", lambda: None)
    src = tmp_path / "logo.png"
    src.write_bytes(_png(256, 256))
    out = icon_mod.to_ico(src)
    assert out.name == "logo.ico" and ico_sizes(out) == [256]
    big = tmp_path / "wide.png"
    big.write_bytes(_png(300, 200))
    with pytest.raises(icon_mod.NeedsPillow):
        icon_mod.to_ico(big)
    jpg = tmp_path / "a.jpg"
    jpg.write_bytes(b"\xff\xd8\xff")
    with pytest.raises(icon_mod.NeedsPillow):
        icon_mod.to_ico(jpg)


def test_to_ico_with_pillow(tmp_path):
    pil = pytest.importorskip("PIL.Image")
    src = tmp_path / "pic.png"
    pil.new("RGBA", (300, 120), (255, 0, 0, 255)).save(src)
    out = icon_mod.to_ico(src)
    assert 256 in ico_sizes(out) and 16 in ico_sizes(out)


def test_prepare_icon_copies_into_project(tmp_path, monkeypatch):
    monkeypatch.setattr(icon_mod, "_pillow", lambda: None)
    proj = tmp_path / "proj"
    proj.mkdir()
    outside = tmp_path / "Downloads"
    outside.mkdir()
    (outside / "logo.png").write_bytes(_png(64, 64))
    ico = easy.prepare_icon(outside / "logo.png", proj)
    assert ico == proj.resolve() / "logo.ico" and ico_sizes(ico) == [64]
    again = easy.prepare_icon(ico, proj)
    assert again == ico


def test_save_easy_settings(tmp_path):
    from pyi_doctor.config import Project

    (tmp_path / "main.py").write_text("print(1)\n")
    (tmp_path / "app.ico").write_bytes(b"")
    p = Project.load(tmp_path, name="Hello", version="1.2.0", publisher="Me", console=False)
    path = easy.save_easy_settings(p, onefile=True)
    q = Project.load(tmp_path)
    assert (q.name, q.version, q.publisher, q.console, q.onefile) == ("Hello", "1.2.0", "Me", False, True)
    app_id = q.app_id
    assert app_id
    p2 = Project.load(tmp_path, version="1.3.0", icon=str(tmp_path / "app.ico"))
    assert easy.save_easy_settings(p2) == path
    q2 = Project.load(tmp_path)
    assert q2.version == "1.3.0" and q2.app_id == app_id and q2.icon == "app.ico"


def test_cli_icon(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(icon_mod, "_pillow", lambda: None)
    src = tmp_path / "a.png"
    src.write_bytes(_png(32, 32))
    assert cli.main(["icon", str(src)]) == 0
    assert capsys.readouterr().out.strip().endswith("a.ico")


# ---------------------------------------------------------------- 2.1.1: error lines, shared folder
def test_error_lines_and_summary():
    from pyi_doctor.summary import error_lines, summary_lines

    rep = Report(project={"name": "A", "version": "1"})
    tail = "\n".join([f"INFO: step {i}" for i in range(30)] + [
        "Traceback (most recent call last):", '  File "x.py"', "OSError: [WinError 5] Access is denied: 'C:\\\\x'"])
    rep.steps.append(Step("portable", "failed", "PyInstaller failed", 0.0, {"log_tail": tail}))
    err = error_lines(rep)
    assert err[0].startswith("INFO: step 28") and err[-1].startswith("OSError")
    assert "PyInstaller error (last lines):" in summary_lines(rep)
    v = easy.result_view(rep, None, "ko")
    assert v["error"][-1].startswith("OSError")


def test_shared_folder(tmp_path, monkeypatch):
    from pyi_doctor.config import Project

    monkeypatch.setenv("PYI_DOCTOR_CACHE", str(tmp_path / "cache"))
    desk = tmp_path / "Desktop"
    desk.mkdir()
    (desk / "webcam_enhancer(7).py").write_text("print(1)\n")
    p = Project.load(desk / "webcam_enhancer(7).py")
    assert easy.shared_folder(p) == str(desk.resolve())
    assert easy._safe_stem(p) == "webcam_enhancer_7"
    from pyi_doctor.preflight import project_checks

    assert p.name == "webcam_enhancer"  # "(7)" copy marker removed
    assert p.output_path == (desk / "webcam_enhancer-pyi-doctor" / "dist").resolve()
    # build files go to the local cache, not the desktop (locked by antivirus / OneDrive: WinError 32)
    assert p.work_path.parent == (tmp_path / "cache" / "work").resolve()
    assert p.work_path.name.startswith("webcam_enhancer-")
    assert any(c.name == "folder" and c.status == "info" for c in project_checks(p))
    own = tmp_path / "Desktop" / "app"
    own.mkdir()
    (own / "main.py").write_text("print(1)\n")
    assert easy.shared_folder(Project.load(own)) is None
    (desk / "assets").mkdir()
    (desk / "assets" / "x.png").write_bytes(b"x")
    (desk / "LICENSE").write_text("x")
    p = Project.load(desk / "webcam_enhancer(7).py")
    assert not p.add_data and not p.license_file  # unrelated desktop files are not picked up


def test_safe_name_copy_markers():
    from pyi_doctor.autodetect import safe_name

    assert safe_name("webcam_enhancer(7)") == "webcam_enhancer"
    assert safe_name("app - Copy (2)") == "app"
    assert safe_name("앱 - 복사본") == "앱"
    assert safe_name("My App (beta)") == "My App (beta)"


def test_missing_imports(tmp_path):
    from pyi_doctor.config import Project

    (tmp_path / "helper.py").write_text("")
    (tmp_path / "main.py").write_text(
        "import os, json\nimport helper\nimport cv2\nfrom surely_missing_pkg_q.sub import x\n"
        "try:\n    import optional_missing_zz\nexcept ImportError:\n    pass\nimport pytest\n")
    miss = easy.missing_imports(Project.load(tmp_path / "main.py"))
    assert "surely_missing_pkg_q" in miss and "optional_missing_zz" not in miss
    assert "helper" not in miss and "os" not in miss and "pytest" not in miss
    import importlib.util

    assert ("opencv-python" in miss) == (importlib.util.find_spec("cv2") is None)
    v = easy.missing_view(miss, "ko")
    assert v["install"] == miss and not v["ok"]
