"""2.1.7: Qt bindings in the native-library check, Qt platform plugin check, error dialogs by text."""

from pyi_doctor import natives, smoke
from pyi_doctor.actions import actions_for
from pyi_doctor.report import Report, Step


def _touch(p):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(b"MZ")


def test_qt_bindings_not_reported_as_missing_natives(tmp_path):
    assert natives.missing_in_bundle(["PySide6", "PyQt5"], tmp_path) == {}


def test_qt_platform_missing(tmp_path):
    root = tmp_path / "_internal" / "PySide6"
    _touch(root / "QtCore.pyd")
    assert natives.qt_platform_missing(["PySide6"], tmp_path) == []  # no QtGui: console use
    _touch(root / "QtGui.pyd")
    assert natives.qt_platform_missing(["PySide6"], tmp_path) == ["PySide6"]
    _touch(root / "plugins" / "platforms" / "qwindows.dll")
    assert natives.qt_platform_missing(["PySide6"], tmp_path) == []
    assert natives.qt_platform_missing(["numpy"], tmp_path) == []


def test_qt_platform_missing_pyqt_linux_layout(tmp_path):
    root = tmp_path / "PyQt6"
    _touch(root / "QtGui.abi3.so")
    assert natives.qt_platform_missing(["PyQt6"], tmp_path) == ["PyQt6"]
    _touch(root / "Qt6" / "plugins" / "platforms" / "libqxcb.so")
    assert natives.qt_platform_missing(["PyQt6"], tmp_path) == []


def test_error_dialog_texts_cover_qt_fatal_box():
    body = ("This application failed to start because no Qt platform plugin could be initialized. "
            "Reinstalling the application may fix this problem.").lower()
    assert any(m in body for m in smoke._ERROR_DIALOG_TEXTS)
    assert not any(m in "hinge demo 110.00° sim" for m in smoke._ERROR_DIALOG_TEXTS)


def test_under_wine_false_off_windows():
    import sys

    if sys.platform != "win32":
        assert smoke._under_wine() is False


def test_actions_for_qt_platform_plugin_and_no_collect_all():
    rep = Report(project={"name": "A", "version": "1"})
    rep.steps.append(Step("portable", "warning", "x", 1.0, {"qt_platform_missing": ["PySide6"]}))
    acts = actions_for(rep)
    kinds = [a.kind for a in acts]
    assert "qt_platform_plugin" in kinds and "collect_all" not in kinds
    a = next(a for a in acts if a.kind == "qt_platform_plugin")
    assert not a.auto and "PySide6.QtGui" in a.text
