"""2.3.0: on a Python newer than every PyInstaller release, build with Python 3.14."""

import sys

import pytest

from pyi_doctor import pyswitch
from pyi_doctor.report import Report, Step


@pytest.fixture
def switch_on(monkeypatch):
    monkeypatch.delenv("PYI_DOCTOR_NO_PYTHON_SWITCH", raising=False)
    monkeypatch.delenv(pyswitch.SWITCHED_ENV, raising=False)
    monkeypatch.delenv(pyswitch.FALLBACK_ENV, raising=False)


def test_newer_python_switches(switch_on, monkeypatch):
    monkeypatch.setattr(pyswitch, "newest_supported", lambda: (3, sys.version_info[1] - 1))
    monkeypatch.setattr(pyswitch, "is_running", lambda v: False)
    assert pyswitch.auto_version() == "3.14"
    monkeypatch.setenv(pyswitch.FALLBACK_ENV, "3.13")
    assert pyswitch.auto_version() == "3.13"


def test_supported_python_stays(switch_on, monkeypatch):
    monkeypatch.setattr(pyswitch, "newest_supported", lambda: tuple(sys.version_info[:2]))
    assert pyswitch.auto_version() is None


def test_opt_out_and_switched(switch_on, monkeypatch):
    monkeypatch.setattr(pyswitch, "newest_supported", lambda: (3, 0))
    monkeypatch.setattr(pyswitch, "is_running", lambda v: False)
    monkeypatch.setenv("PYI_DOCTOR_NO_PYTHON_SWITCH", "1")
    assert pyswitch.auto_version() is None
    monkeypatch.delenv("PYI_DOCTOR_NO_PYTHON_SWITCH")
    monkeypatch.setenv(pyswitch.SWITCHED_ENV, "3.14")
    assert pyswitch.auto_version() is None


def test_newest_supported_reads_requires_python(monkeypatch):
    import importlib.metadata as md

    monkeypatch.setattr(md, "metadata", lambda name: {"Requires-Python": "<3.16,>=3.8"})
    assert pyswitch.newest_supported() == (3, 15)

    def missing(name):
        raise md.PackageNotFoundError(name)

    monkeypatch.setattr(md, "metadata", missing)
    assert pyswitch.newest_supported() == (3, 15)


def test_report_roundtrip():
    r = Report(project={"name": "A", "version": "1"}, steps=[Step("portable", "ok", "x", 1.5, {"k": 1}),
                                                          Step("smoke", "failed", "y")])
    back = Report.from_dict(r.to_dict())
    assert back.to_dict() == r.to_dict() and back.ok is False


def test_build_all_hands_off(switch_on, monkeypatch, make_project):
    from pyi_doctor import pipeline

    seen = {}
    monkeypatch.setattr(pyswitch, "auto_version", lambda: "3.14")

    def fake(version, project, kwargs, log=None, cache=None):
        seen.update(version=version, kwargs=kwargs)
        return Report(project={"name": project.name})

    monkeypatch.setattr(pyswitch, "build_all_with", fake)
    rep = pipeline.build_all(make_project(), installer=False, target="win")
    assert seen["version"] == "3.14" and seen["kwargs"]["installer"] is False and seen["kwargs"]["target"] == "win"
    assert rep.project["name"] == "DemoApp"
    seen.clear()
    monkeypatch.setattr(pyswitch, "auto_version", lambda: None)
    with pytest.raises(Exception):
        pipeline.build_all(make_project(), target="bogus")
    assert not seen
