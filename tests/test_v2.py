"""2.0 features: bundle inspection, compare, actions, --fix, settings writer, explain, MCP server."""

import importlib.util
import io
import json
import marshal
import struct
import zlib

import pytest

from pe_builder import build_pe
from pyi_doctor import antivirus, bundle, cli, fix, mcp, pe
from pyi_doctor.actions import Action, actions_for, file_actions, module_actions
from pyi_doctor.explain import explain, topics
from pyi_doctor.report import Report, Step

_TOC = "!IIIIBc"
_TOC_LEN = struct.calcsize(_TOC)


def _pyz(names):
    toc = [(n, (0, 0, 0)) for n in names]
    body = marshal.dumps(toc)
    return b"PYZ\0" + importlib.util.MAGIC_NUMBER + struct.pack("!i", 12) + body


def _archive(entries, pyvers=313, pylib=b"python313.dll"):
    """CArchive bytes (PyInstaller 6 layout) for [(name, typecode, data, compress)]."""
    out = bytearray()
    toc = bytearray()
    for name, typ, data, comp in entries:
        blob = zlib.compress(data) if comp else data
        off = len(out)
        out += blob
        raw = name.encode()
        nlen = len(raw) + 1
        if (_TOC_LEN + nlen) % 16:
            nlen += 16 - (_TOC_LEN + nlen) % 16
        toc += struct.pack(_TOC + f"{nlen}s", _TOC_LEN + nlen, off, len(blob), len(data), int(comp), typ.encode(), raw)
    toc_off = len(out)
    out += toc
    length = toc_off + len(toc) + struct.calcsize("!8sIIII64s")
    out += struct.pack("!8sIIII64s", bundle.COOKIE_MAGIC, length, toc_off, len(toc), pyvers, pylib)
    return bytes(out)


def _exe(tmp_path, name="a.exe", modules=("json", "app"), extra=(), **pe_kw):
    entries = [("pyiboot01_bootstrap", "s", b"x", True), ("main", "s", b"y", True),
               ("pyi-contents-directory _internal", "o", b"", False)]
    entries += list(extra)
    entries.append(("PYZ.pyz", "z", _pyz(modules), False))
    p = tmp_path / name
    p.write_bytes(build_pe(**pe_kw) + _archive(entries))
    return p


# ------------------------------------------------------------ bundle
def test_inspect_onefile(tmp_path):
    exe = _exe(tmp_path, modules=("json", "pynput.keyboard", "numpy.core"),
               extra=[("python313.dll", "b", b"\0" * 5000, True), ("assets/logo.png", "x", b"p" * 10, True)])
    b = bundle.inspect(exe)
    assert b.readable and b.layout == "onefile" and b.python == "3.13" and b.pylib == "python313.dll"
    assert b.scripts == ["main"] and b.options == ["pyi-contents-directory _internal"]
    assert b.modules == ["json", "numpy.core", "pynput.keyboard"]
    assert b.binaries == ["python313.dll"] and b.datas == ["assets/logo.png"]
    assert b.largest[0].name == "python313.dll" and b.largest[0].size == 5000
    assert "pynput" in b.sensitive and any(h.startswith("numpy") for h in b.heavy)
    lines = bundle.bundle_lines(b)
    assert any("pynput" in x for x in lines)
    assert "sensitive modules: pynput" in bundle.bundle_lines(b, brief=True)


def test_inspect_onedir_sizes(tmp_path):
    folder = tmp_path / "App"
    (folder / "_internal" / "PIL").mkdir(parents=True)
    (folder / "_internal" / "PIL" / "_imaging.pyd").write_bytes(b"\0" * 300)
    (folder / "_internal" / "python313.dll").write_bytes(b"\0" * 900)
    (folder / "_internal" / "data.txt").write_bytes(b"1")
    exe = _exe(folder, name="App.exe")
    b = bundle.inspect(exe)
    assert b.layout == "onedir" and b.file_count == 4
    assert [g.name for g in b.largest[:2]] == ["python313.dll", "PIL/"]
    assert "PIL/_imaging.pyd" in b.binaries and "data.txt" in b.datas


def test_inspect_not_pyinstaller(tmp_path):
    p = tmp_path / "x.exe"
    p.write_bytes(build_pe())
    b = bundle.inspect(p)
    assert not b.readable and "not readable" in b.notes[0]
    p.write_bytes(build_pe(cookie=True))  # marker only, no valid archive
    assert not bundle.inspect(p).readable


def test_compare(tmp_path):
    a = _exe(tmp_path, "a.exe", modules=("json",))
    b = _exe(tmp_path, "b.exe", modules=("json", "requests.api"), extra=[("x.dll", "b", b"1" * 100, False)])
    c = bundle.compare(a, b)
    assert c["modules_added"] == ["requests"] and c["binaries_added"] == ["x.dll"] and c["size"]["delta"] > 0
    lines = bundle.compare_lines(c)
    assert any(x.startswith("modules added: requests") for x in lines)


# ------------------------------------------------------------ antivirus
def test_wx_section_and_sensitive_factor(tmp_path):
    p = tmp_path / "w.exe"
    p.write_bytes(build_pe(sections=(".text", ".data"), wx=(".data",)))
    info = pe.parse(p)
    assert info.wx_sections == [".data"]
    d = antivirus.diagnose(p, defender=False, expect_pyinstaller=False)
    assert "wx_section" in [f.key for f in d.factors]
    exe = _exe(tmp_path, modules=("browser_cookie3",))
    d = antivirus.diagnose(exe, defender=False, bootloader="custom")
    assert "sensitive_modules" in [f.key for f in d.factors] and d.bundle["sensitive"] == ["browser_cookie3"]
    assert "wx_section" not in [f.key for f in d.factors]


def test_upx_not_double_counted(tmp_path):
    p = tmp_path / "u.exe"
    p.write_bytes(build_pe(sections=("UPX0", "UPX1"), wx=("UPX0", "UPX1")))
    keys = [f.key for f in antivirus.diagnose(p, defender=False, expect_pyinstaller=False).factors]
    assert "upx" in keys and "wx_section" not in keys


# ------------------------------------------------------------ actions
def test_module_actions():
    acts = module_actions(["json.decoder", "surely_not_installed_xyz", "cv2"])
    assert acts[0].kind == "add_hidden_import" and acts[0].auto and acts[0].value == "json.decoder"
    assert acts[1].kind == "install_package" and not acts[1].auto
    if importlib.util.find_spec("cv2") is None:
        assert acts[2].value == "opencv-python"


def test_file_actions(make_project, tmp_path):
    (tmp_path / "res").mkdir()
    (tmp_path / "res" / "a.txt").write_text("1")
    (tmp_path / "local.cfg").write_text("1")
    p = make_project()
    acts = file_actions(["/tmp/_MEI12345/res/a.txt", "C:\\x\\App\\_internal\\gone\\b.txt", "local.cfg"], p)
    auto = [a for a in acts if a.auto]
    assert [a.value for a in auto] == ["res/a.txt=res"]
    assert any(a.kind == "note" and "gone/b.txt" in a.text for a in acts)
    assert any(a.kind == "fix_data_path" for a in acts)
    assert any(a.kind == "add_data" and a.value == "local.cfg=." and not a.auto for a in acts)


def test_file_actions_finds_moved_file(make_project, tmp_path):
    (tmp_path / "src" / "assets").mkdir(parents=True)
    (tmp_path / "src" / "assets" / "logo.png").write_bytes(b"1")
    acts = file_actions(["/tmp/_MEI1/assets/logo.png"], make_project())
    assert acts[0].auto and acts[0].value == "src/assets/logo.png=assets"


def _failed_report(missing):
    r = Report(project={"name": "A", "version": "1"})
    r.steps = [Step("portable", "ok", "x"),
               Step("smoke", "failed", "onedir: failed", data={"results": [
                   {"missing_modules": missing, "missing_files": [], "dll_errors": [], "suggestions": []}]})]
    return r


def test_actions_for_and_result_dict(make_project):
    from pyi_doctor.summary import result_dict

    p = make_project()
    acts = actions_for(_failed_report(["json.decoder"]), p)
    assert acts[0].kind == "add_hidden_import" and acts[0].to_dict()["auto"] is True
    assert any(a.kind == "set_app_id" for a in acts)
    d = result_dict(_failed_report(["json.decoder"]), p)
    assert d["ok"] is False and d["steps"][0]["name"] == "smoke" and d["actions"][0]["value"] == "json.decoder"


# ------------------------------------------------------------ --fix
def test_build_with_fixes(make_project, monkeypatch):
    import pyi_doctor.pipeline as pipeline

    calls = []

    def fake_build_all(project, **kw):
        calls.append(list(project.hidden_imports))
        if "json.decoder" not in project.hidden_imports:
            return _failed_report(["json.decoder"])
        r = Report(project={"name": "A", "version": "1"})
        r.steps = [Step("portable", "ok", "x"), Step("smoke", "ok", "fine")]
        return r

    monkeypatch.setattr(pipeline, "build_all", fake_build_all)
    monkeypatch.setattr(pipeline, "_write_reports", lambda *a: None)
    p = make_project()
    report, applied = fix.build_with_fixes(p, rounds=4)
    assert report.ok and calls == [[], ["json.decoder"]]
    assert [(a.key, a.value) for a in applied] == [("hidden_imports", "json.decoder")]
    assert report.project["fixes"][0]["value"] == "json.decoder"
    calls.clear()
    report, applied = fix.build_with_fixes(make_project(entry="main.py"), rounds=1)
    assert not report.ok and len(calls) == 1 and len(applied) == 1


def test_save_settings(tmp_path):
    cfg = tmp_path / "pyproject.toml"
    cfg.write_text('[project]\nname = "x"\n\n[tool.pyi-doctor]\nentry = "main.py"\nhidden_imports = [\n  "a",\n  "b",  # c\n]\n'
                   '# add_data = []\n\n[tool.other]\nk = 1\n')
    fix.save_settings(cfg, {"hidden_imports": ["a", "b", "c"], "add_data": ["res=res"]})
    text = cfg.read_text()
    from pyi_doctor.config import _load_toml

    data = _load_toml(cfg)
    assert data["tool"]["pyi-doctor"]["hidden_imports"] == ["a", "b", "c"]
    assert data["tool"]["pyi-doctor"]["add_data"] == ["res=res"] and data["tool"]["other"]["k"] == 1
    assert "# add_data" not in text
    new = tmp_path / "new.toml"
    fix.save_settings(new, {"hidden_imports": ["z"]})
    assert _load_toml(new)["tool"]["pyi-doctor"]["hidden_imports"] == ["z"]


def test_save_fixes_writes_guessed_block(make_project, tmp_path):
    from pyi_doctor.config import Project, _load_toml

    (tmp_path / "pyproject.toml").write_text('[project]\nname = "demo"\nversion = "1.0.0"\n')
    p = make_project()
    p.hidden_imports.append("json.decoder")
    path = fix.save_fixes(p, [Action("add_hidden_import", "t", key="hidden_imports", value="json.decoder", auto=True)])
    tool = _load_toml(path)["tool"]["pyi-doctor"]
    assert tool["entry"] == "main.py" and tool["hidden_imports"] == ["json.decoder"] and tool["app_id"]
    assert Project.load(path).hidden_imports == ["json.decoder"]


# ------------------------------------------------------------ explain
def test_explain():
    assert "+10" in explain("wx-section") and "what to do" in explain("sensitive_modules")
    assert "add_hidden_import" in explain("add_hidden_import")
    assert "exit codes" in explain("exit-codes") and explain("nope") is None
    assert any("upx" in t for t in topics())


# ------------------------------------------------------------ cli
def test_cli_inspect_compare_explain(tmp_path, capsys):
    a = _exe(tmp_path, "a.exe", modules=("json",))
    b = _exe(tmp_path, "b.exe", modules=("json", "mss"))
    assert cli.main(["inspect", str(a), "--json", "--brief"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["modules"] == 1
    assert cli.main(["inspect", str(a)]) == 0 and "entry scripts: main" in capsys.readouterr().out
    assert cli.main(["inspect", str(tmp_path / "nope.exe")]) == 2
    assert cli.main(["compare", str(a), str(b), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["sensitive_added"] == ["mss"]
    assert cli.main(["explain", "upx"]) == 0 and "+30" in capsys.readouterr().out
    assert cli.main(["explain", "zzz"]) == 2


def test_cli_build_json(tmp_path, capsys, monkeypatch):
    import pyi_doctor.pipeline as pipeline

    (tmp_path / "main.py").write_text("print(1)\n")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(pipeline, "build_all", lambda project, **kw: _failed_report(["json.decoder"]))
    assert cli.main(["build", "--json", "--no-check", "--brief"]) == 1
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False and out["actions"][0]["kind"] == "add_hidden_import"
    assert cli.main(["build", str(tmp_path / "missing.py"), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["error"]


# ------------------------------------------------------------ MCP
def _rpc(lines):
    out = io.StringIO()
    mcp.serve(io.StringIO("\n".join(json.dumps(x) for x in lines) + "\n"), out)
    return [json.loads(x) for x in out.getvalue().splitlines()]


def test_mcp_protocol(tmp_path):
    exe = _exe(tmp_path, modules=("json", "pynput"))
    res = _rpc([
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "inspect", "arguments": {"file": str(exe)}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "diagnose", "arguments": {"file": "nope.exe"}}},
        {"jsonrpc": "2.0", "id": 5, "method": "nope"},
        {"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "explain", "arguments": {"key": "upx"}}},
        {"jsonrpc": "2.0", "id": 7, "method": "ping"},
    ])
    assert [r["id"] for r in res] == [1, 2, 3, 4, 5, 6, 7]
    assert res[0]["result"]["protocolVersion"] == "2024-11-05" and res[0]["result"]["serverInfo"]["name"] == "pyi-doctor"
    names = {t["name"] for t in res[1]["result"]["tools"]}
    assert {"check", "build", "diagnose", "inspect", "compare", "smoke", "explain"} <= names
    assert res[2]["result"]["structuredContent"]["sensitive"] == ["pynput"] and not res[2]["result"]["isError"]
    assert res[3]["result"]["isError"] and "not found" in res[3]["result"]["content"][0]["text"]
    assert res[4]["error"]["code"] == -32601
    assert "+30" in res[5]["result"]["structuredContent"]["text"]
    assert res[6]["result"] == {}


def test_mcp_parse_error_and_check(tmp_path, monkeypatch):
    out = io.StringIO()
    mcp.serve(io.StringIO("not json\n"), out)
    assert json.loads(out.getvalue())["error"]["code"] == -32700
    (tmp_path / "main.py").write_text("print(1)\n")
    r = mcp.call_tool("check", {"path": str(tmp_path)})
    data = r["structuredContent"]
    assert "ok" in data and data["guessed"].startswith("guessed: entry=main.py")


@pytest.mark.parametrize("tool", sorted(mcp.HANDLERS))
def test_mcp_tool_schemas(tool):
    t = next(x for x in mcp.TOOLS if x["name"] == tool)
    assert t["inputSchema"]["type"] == "object" and t["description"]


def test_file_actions_windows_repr_path(make_project, tmp_path):
    (tmp_path / "stuff").mkdir()
    (tmp_path / "stuff" / "greet.txt").write_text("1")
    raw = "C:\\\\Users\\\\me\\\\Temp\\\\App\\\\_internal\\\\stuff\\\\greet.txt"  # as printed by repr()
    acts = file_actions([raw], make_project())
    assert acts[0].auto and acts[0].value == "stuff/greet.txt=stuff"
    from pyi_doctor.smoke import analyze_output

    out = analyze_output(f"FileNotFoundError: [Errno 2] No such file or directory: '{raw}'")
    assert out["file"] == ["C:\\Users\\me\\Temp\\App\\_internal\\stuff\\greet.txt"]
