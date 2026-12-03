"""2.1 features: VirusTotal scan, signing, new actions, MCP scan tool."""

import io
import json
import shutil
import subprocess
import urllib.error

import pytest

from pe_builder import build_pe
from pyi_doctor import cli, mcp, pe, signing, virustotal as vt
from pyi_doctor.actions import actions_for
from pyi_doctor.report import Report, Step


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _opener(routes):
    """Fake urlopen: routes maps (method, url suffix) -> dict or HTTP status code."""
    calls = []

    def op(req, timeout):
        key = (req.get_method(), req.full_url.split("/api/v3", 1)[1])
        calls.append((key, dict(req.header_items())))
        val = routes[key]
        if callable(val):
            val = val()
        if isinstance(val, int):
            raise urllib.error.HTTPError(req.full_url, val, "err", {}, None)
        return _Resp(json.dumps(val).encode())
    op.calls = calls
    return op


def _exe(tmp_path, name="app.exe"):
    f = tmp_path / name
    f.write_bytes(build_pe())
    return f


def _report(engine_results):
    return {"data": {"attributes": {"last_analysis_stats": {"malicious": 2, "suspicious": 0, "undetected": 60,
                                                            "harmless": 0, "type-unsupported": 8},
                                    "last_analysis_results": engine_results}}}


RESULTS = {
    "Microsoft": {"category": "malicious", "engine_name": "Microsoft", "result": "Trojan:Win32/Wacatac.B!ml"},
    "SomeAV": {"category": "malicious", "engine_name": "SomeAV", "result": "Gen.Py"},
    "Clean": {"category": "undetected", "engine_name": "Clean", "result": None},
}


def test_scan_found(tmp_path):
    exe = _exe(tmp_path)
    from pyi_doctor.antivirus import sha256_file

    sha = sha256_file(exe)
    op = _opener({("GET", f"/files/{sha}"): _report(RESULTS)})
    r = vt.scan(exe, key="k", opener=op)
    assert r.status == "found" and r.flagged == 2 and r.engines == 62
    assert [d.engine for d in r.detections] == ["Microsoft", "SomeAV"]
    assert r.detections[0].contact.startswith("https://www.microsoft.com/")
    assert r.detections[1].contact == vt.CONTACTS_PAGE
    assert r.link.endswith(sha)
    assert op.calls[0][1].get("X-apikey") == "k"
    lines = vt.scan_lines(r)
    assert "2/62" in lines[0] and any("false positive:" in x for x in lines)
    b = r.brief_dict()
    assert b["flagged"] == 2 and b["detections"][0].startswith("Microsoft:")


def test_scan_not_found_without_upload_sends_only_hash(tmp_path):
    exe = _exe(tmp_path)
    from pyi_doctor.antivirus import sha256_file

    op = _opener({("GET", f"/files/{sha256_file(exe)}"): 404})
    r = vt.scan(exe, key="k", opener=op)
    assert r.status == "not_found" and "--upload" in r.message
    assert all(c[0][0] == "GET" for c in op.calls)


def test_scan_upload_and_poll(tmp_path):
    exe = _exe(tmp_path)
    from pyi_doctor.antivirus import sha256_file

    states = iter([{"data": {"attributes": {"status": "queued"}}},
                   {"data": {"attributes": {"status": "completed", "stats": {"malicious": 0, "undetected": 70},
                                            "results": {"A": {"category": "undetected"}}}}}])
    op = _opener({("GET", f"/files/{sha256_file(exe)}"): 404,
                  ("POST", "/files"): {"data": {"id": "an1"}},
                  ("GET", "/analyses/an1"): lambda: next(states)})
    r = vt.scan(exe, key="k", upload=True, opener=op, sleep=lambda s: None, wait=60)
    assert r.status == "uploaded" and r.flagged == 0 and r.engines == 70 and not r.detections
    post = [c for c in op.calls if c[0][0] == "POST"][0]
    assert "multipart/form-data" in post[1]["Content-type"]


def test_scan_upload_no_wait(tmp_path):
    exe = _exe(tmp_path)
    from pyi_doctor.antivirus import sha256_file

    op = _opener({("GET", f"/files/{sha256_file(exe)}"): 404, ("POST", "/files"): {"data": {"id": "x"}}})
    r = vt.scan(exe, key="k", upload=True, wait=0, opener=op)
    assert r.status == "queued"


def test_scan_errors(tmp_path, monkeypatch):
    exe = _exe(tmp_path)
    for name in vt.KEY_ENV:
        monkeypatch.delenv(name, raising=False)
    assert vt.scan(exe).status == "no_key"
    from pyi_doctor.antivirus import sha256_file

    r = vt.scan(exe, key="bad", opener=_opener({("GET", f"/files/{sha256_file(exe)}"): 401}))
    assert r.status == "error" and "401" in r.message

    def boom(req, timeout):
        raise urllib.error.URLError("offline")
    assert vt.scan(exe, key="k", opener=boom).status == "error"
    monkeypatch.setenv("VT_API_KEY", "envkey")
    assert vt.api_key() == "envkey"


def test_contact_for():
    assert vt.contact_for("ESET-NOD32").startswith("https://support.eset.com")
    assert vt.contact_for("McAfeeD") == vt.FP_CONTACTS["mcafee"]
    assert vt.contact_for("Unknown") == vt.CONTACTS_PAGE


def test_cli_scan(tmp_path, monkeypatch, capsys):
    exe = _exe(tmp_path)
    r = vt.ScanResult(str(exe), "ab", "found", {"malicious": 1, "undetected": 9},
                      [vt.Detection("X", "malicious", "Bad", vt.CONTACTS_PAGE)], "link")
    monkeypatch.setattr(vt, "scan", lambda p, **kw: r)
    assert cli.main(["scan", str(exe), "--json", "--brief"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["flagged"] == 1
    assert cli.main(["scan", str(exe), "--fail-on-detection", "--no-brief"]) == 1
    assert "1/10" in capsys.readouterr().out
    assert cli.main(["scan", str(tmp_path / "missing.exe")]) == 2


def test_sign_config(monkeypatch, tmp_path):
    with pytest.raises(Exception, match="certificate"):
        signing.SignConfig().validate()
    pfx = tmp_path / "c.pfx"
    pfx.write_bytes(b"x")
    monkeypatch.setenv("PYI_DOCTOR_SIGN_PFX", str(pfx))
    cfg = signing.SignConfig.from_env(timestamp_url="http://ts")
    assert cfg.method == "pfx" and cfg.timestamp_url == "http://ts"
    cfg.validate()
    with pytest.raises(Exception, match="both"):
        signing.SignConfig(dlib=str(pfx)).validate()


def test_signtool_commands(tmp_path):
    tool = tmp_path / "signtool.exe"
    f = [tmp_path / "a.exe"]
    c = signing.signtool_command(tool, signing.SignConfig(pfx="c.pfx"), f, "pw")
    assert c[:2] == [str(tool), "sign"] and ["/f", "c.pfx"] == c[c.index("/f"):c.index("/f") + 2]
    assert "/p" in c and signing.DEFAULT_TIMESTAMP in c and c[-1] == str(f[0])
    assert "pw" not in signing.redact(c, "pw")
    c = signing.signtool_command(tool, signing.SignConfig(thumbprint="AB", timestamp_url="none"), f)
    assert "/sha1" in c and "/tr" not in c and "/td" not in c
    c = signing.signtool_command(tool, signing.SignConfig(dlib="d.dll", metadata="m.json"), f)
    assert "/dlib" in c and "/dmdf" in c and signing.AZURE_TIMESTAMP in c
    with pytest.raises(Exception, match="pfx"):
        signing.osslsigncode_command(tool, signing.SignConfig(thumbprint="AB"), f[0], f[0])


def test_sign_signtool_fake_runner(tmp_path, monkeypatch):
    exe = _exe(tmp_path)
    pfx = tmp_path / "c.pfx"
    pfx.write_bytes(b"x")
    monkeypatch.setenv(signing.PASSWORD_ENV, "secret")
    seen = {}

    def runner(cmd, timeout):
        seen["cmd"] = cmd
        exe.write_bytes(build_pe(signature=b"\0" * 64))  # what signtool would do
        return subprocess.CompletedProcess(cmd, 0, b"Done Adding Additional Store\nSuccessfully signed")
    cfg = signing.SignConfig(pfx=str(pfx), tool=str(tmp_path / "signtool.exe"))
    (tmp_path / "signtool.exe").write_bytes(b"")
    res = signing.sign([exe], cfg, runner=runner, platform="win32")
    assert res[0].ok and "secret" in seen["cmd"]

    def failing(cmd, timeout):
        return subprocess.CompletedProcess(cmd, 1, b"SignTool Error: password secret is not correct")
    res = signing.sign([exe], cfg, runner=failing, platform="win32")
    assert not res[0].ok and "secret" not in res[0].message and "SignTool Error" in res[0].message


@pytest.mark.skipif(shutil.which("osslsigncode") is None or shutil.which("openssl") is None,
                    reason="needs osslsigncode and openssl")
def test_sign_osslsigncode_real(tmp_path, monkeypatch):
    key, crt, pfx = tmp_path / "k.pem", tmp_path / "c.pem", tmp_path / "t.pfx"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-keyout", str(key), "-out", str(crt),
                    "-days", "2", "-nodes", "-subj", "/CN=pyi-doctor test"], check=True, capture_output=True)
    subprocess.run(["openssl", "pkcs12", "-export", "-out", str(pfx), "-inkey", str(key), "-in", str(crt),
                    "-passout", "pass:pw123"], check=True, capture_output=True)
    exe = _exe(tmp_path)
    assert not pe.parse(exe).signed
    monkeypatch.setenv(signing.PASSWORD_ENV, "pw123")
    res = signing.sign([exe], signing.SignConfig(pfx=str(pfx), timestamp_url="none"), platform="linux")
    assert res[0].ok, res[0].message
    assert pe.parse(exe).signed
    # two files with the same name in different folders
    (tmp_path / "x").mkdir()
    (tmp_path / "y").mkdir()
    same = [_exe(tmp_path / "x", "App.exe"), _exe(tmp_path / "y", "App.exe")]
    res = signing.sign(same, signing.SignConfig(pfx=str(pfx), timestamp_url="none"), platform="linux")
    assert all(r.ok for r in res) and all(pe.parse(f).signed for f in same)
    monkeypatch.setenv(signing.PASSWORD_ENV, "wrong")
    exe2 = _exe(tmp_path, "b.exe")
    res = signing.sign([exe2], signing.SignConfig(pfx=str(pfx), timestamp_url="none"), platform="linux")
    assert not res[0].ok and not pe.parse(exe2).signed


def test_sign_no_tool(tmp_path, monkeypatch):
    exe = _exe(tmp_path)
    pfx = tmp_path / "c.pfx"
    pfx.write_bytes(b"x")
    monkeypatch.setattr(signing.shutil, "which", lambda n: None)
    with pytest.raises(Exception, match="osslsigncode"):
        signing.sign([exe], signing.SignConfig(pfx=str(pfx)), platform="linux")


def test_actions_for_sign_and_virustotal():
    rep = Report(project={"name": "A", "version": "1"})
    rep.steps.append(Step("sign", "failed", "0/1 file(s) signed (pfx); bad password", 0.0, {}))
    rep.steps.append(Step("virustotal", "warning", "x", 0.0, {"results": [
        {"path": "/d/A.exe", "status": "found", "flagged": 2, "engines": 70, "link": "L",
         "detections": [{"engine": "Microsoft", "category": "malicious", "result": "T", "contact": "C"}]},
        {"path": "/d/B.exe", "status": "no_key", "flagged": 0, "engines": 0, "message": "set VT_API_KEY",
         "detections": []}]}))
    kinds = [a.kind for a in actions_for(rep)]
    assert kinds[:3] == ["sign_failed", "virustotal_detection", "virustotal_error"]
    md = rep.to_markdown()
    assert "## VirusTotal" in md and "Microsoft: T" in md


def test_notes_section():
    r = vt.ScanResult("/x/A.exe", "s", "found", {"malicious": 1, "undetected": 1},
                      [vt.Detection("Microsoft", "malicious", "T", "C")], "L")
    text = vt.notes_section([r, vt.ScanResult("/x/B.exe", "s", "not_found")])
    assert "A.exe: 1/2" in text and "Microsoft: T -> C" in text and "B.exe" not in text


def test_mcp_scan_tool(tmp_path, monkeypatch):
    names = [t["name"] for t in mcp.TOOLS]
    assert "scan" in names and set(names) == set(mcp.HANDLERS)
    exe = _exe(tmp_path)
    r = vt.ScanResult(str(exe), "s", "found", {"malicious": 1, "undetected": 1},
                      [vt.Detection("Microsoft", "malicious", "T", "C")], "L")
    got = {}

    def fake(p, **kw):
        got.update(kw)
        return r
    monkeypatch.setattr(vt, "scan", fake)
    out = mcp.call_tool("scan", {"file": str(exe)})
    assert not out["isError"] and out["structuredContent"]["contacts"] == {"Microsoft": "C"}
    assert got["upload"] is False


def test_build_rejects_bad_virustotal_mode(tmp_path):
    from pyi_doctor.config import Project
    from pyi_doctor.errors import PyiDoctorError
    from pyi_doctor.pipeline import build_all

    (tmp_path / "main.py").write_text("print(1)\n")
    with pytest.raises(PyiDoctorError, match="virustotal"):
        build_all(Project(entry=str(tmp_path / "main.py"), name="A", version="1"), virustotal="maybe")
