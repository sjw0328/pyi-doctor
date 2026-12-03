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
