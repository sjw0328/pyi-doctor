"""Plain-language helpers for the beginner screen of the window ("Easy" tab).

Everything here is display logic without tkinter, so it can be tested
without a screen: texts in English and Korean, what was guessed about the
app, progress from the build log, and the result explained without jargon.
"""

from __future__ import annotations

import locale
import os
import re
import subprocess
import sys
from typing import Dict, List, Optional, Tuple

STEP_ORDER = ["portable", "onefile", "licenses", "sbom", "smoke", "sign", "installer", "diagnose", "virustotal",
              "release"]

TEXTS: Dict[str, Dict[str, str]] = {
    "en": {
        "tab": "Easy",
        "title": "Turn your Python app into a Windows program",
        "step1": "1. Choose your app",
        "pick_file": "Choose .py file...",
        "pick_folder": "Choose folder...",
        "nothing": "No app chosen yet.",
        "step2": "2. Check the settings",
        "icon_pick": "Choose icon...",
        "icon_hint": ".ico, .png or .jpg (converted to .ico)",
        "version": "Version",
        "publisher": "Made by",
        "save": "Save settings",
        "saved": "Saved to {path}",
        "needs_pillow": "Converting this picture needs the Pillow package. Install it now?",
        "icon_done": "Icon ready: {path}",
        "name": "Program name",
        "window": "Window app (no black console window)",
        "console": "Console app (shows a text window)",
        "onefile": "Also make a single .exe file",
        "autofix": "Fix missing modules and files automatically",
        "step3": "3. Make it",
        "build": "Make my program",
        "building": "Working... this can take a few minutes (more for apps with OpenCV, NumPy and similar).",
        "smoke_running": "Start test: pyi-doctor starts your app minimized, checks that it keeps running, then "
                         "closes it. If you see it open and close, that is the test, not a crash.",
        "relaunch": "Your script starts sys.executable ({where}). In the exe that is the app itself, so the app "
                    "opens again and again. Run that part only outside the exe: "
                    "if not getattr(sys, 'frozen', False): ...",
        "checking": "Checking your computer and app...",
        "open": "Open result folder",
        "details": "Show details",
        "ok_title": "Done. Your program is ready.",
        "fail_title": "It did not work yet.",
        "stopped_title": "Something needs to be fixed before building.",
        "files": "Files to share",
        "todo": "What to do next",
        "fixed": "Fixed automatically",
        "install": "Install {pkgs} and try again",
        "installing": "Installing {pkgs}...",
        "installed": "Installed. Making the program again...",
        "smoke": "Start test",
        "smoke_alive": "passed - the app started and kept running for {secs}s; pyi-doctor then closed it on purpose",
        "smoke_exit": "passed - the app started and ended by itself without an error (code {code})",
        "smoke_failed": "failed - {why}. Press 'Show details' for the app's output",
        "smoke_skipped": "not run ({why})",
        "smoke_note": "The start test opens your app and closes it again. That closing is done by pyi-doctor, "
                      "not a crash; only 'failed' here means a problem.",
        "install_failed": "Install failed",
        "risk_low": "Antivirus risk: low",
        "risk_medium": "Antivirus risk: medium - see 'What to do next'",
        "risk_high": "Antivirus risk: high - see 'What to do next'",
        "note": "Results are checks by rules, not a guarantee. Test the program on another PC before sharing it.",
        "error": "Error from PyInstaller",
        "missing_title": "Some packages your app uses are not installed.",
        "optional_title": "Some packages your app uses when present are not installed.",
        "optional": "Your app tries to load {pkgs}, which this Python does not have. The exe gets only what this "
                    "Python has, so the parts of your app that use them may not work in the exe. Install them with "
                    "the button below, or press the build button again to build without them.",
        "missing": "Your app imports {pkgs}, which this Python does not have. Install with the button below; "
                   "the program is made right after.",
        "locked": "A file stayed in use even after several tries (usually antivirus or OneDrive). Close the program "
                  "built before and any folder window showing it, then press the button again.",
        "guessed": "Found",
        "entry": "Start file",
        "icon": "Icon",
        "no_icon": "none (default icon)",
        "lang": "한국어",
        "advanced": "Advanced",
        "shortcut": "Add desktop shortcut",
        "shortcut_done": "Shortcut created: {path}",
        "shortcut_failed": "Could not create the shortcut",
    },
    "ko": {
        "tab": "쉬운 빌드",
        "title": "파이썬 앱을 윈도우 프로그램으로 만들기",
        "step1": "1. 앱 고르기",
        "pick_file": ".py 파일 선택...",
        "pick_folder": "폴더 선택...",
        "nothing": "아직 고른 앱이 없습니다.",
        "step2": "2. 설정 확인",
        "icon_pick": "아이콘 선택...",
        "icon_hint": ".ico, .png, .jpg (자동으로 .ico로 바꿈)",
        "version": "버전",
        "publisher": "만든 사람/회사",
        "save": "설정 저장",
        "saved": "저장했습니다: {path}",
        "needs_pillow": "이 그림을 바꾸려면 Pillow 패키지가 필요합니다. 지금 설치할까요?",
        "icon_done": "아이콘 준비됨: {path}",
        "name": "프로그램 이름",
        "window": "창 프로그램 (검은 콘솔 창 없음)",
        "console": "콘솔 프로그램 (글자 창이 뜸)",
        "onefile": "exe 파일 하나짜리도 만들기",
        "autofix": "빠진 모듈·파일 자동으로 고치기",
        "step3": "3. 만들기",
        "build": "프로그램 만들기",
        "building": "만드는 중... 몇 분 걸릴 수 있습니다(OpenCV·NumPy 같은 패키지를 쓰면 더 걸립니다).",
        "smoke_running": "시작 테스트: pyi-doctor가 앱을 최소화한 채로 켜서 계속 실행되는지 확인한 뒤 직접 끕니다. "
                         "앱이 켜졌다 꺼지는 것이 보여도 테스트이며, 튕긴 것이 아닙니다.",
        "relaunch": "스크립트가 sys.executable을 실행합니다({where}). exe에서는 이것이 앱 자신이라 앱이 계속 "
                    "다시 켜집니다. 그 부분은 exe가 아닐 때만 실행하세요: if not getattr(sys, 'frozen', False): ...",
        "checking": "컴퓨터와 앱을 점검하는 중...",
        "open": "결과 폴더 열기",
        "details": "자세히 보기",
        "ok_title": "완료. 프로그램이 만들어졌습니다.",
        "fail_title": "아직 완성되지 않았습니다.",
        "stopped_title": "만들기 전에 고칠 것이 있습니다.",
        "files": "나눠 줄 파일",
        "todo": "다음에 할 일",
        "fixed": "자동으로 고친 것",
        "install": "{pkgs} 설치하고 다시 시도",
        "installing": "{pkgs} 설치 중...",
        "installed": "설치했습니다. 프로그램을 다시 만드는 중...",
        "smoke": "시작 테스트",
        "smoke_alive": "통과 - 앱이 켜져서 {secs}초 동안 계속 실행됐고, 그 뒤 pyi-doctor가 일부러 껐습니다",
        "smoke_exit": "통과 - 앱이 켜졌다가 오류 없이 스스로 끝났습니다(코드 {code})",
        "smoke_failed": "실패 - {why}. '자세히 보기'에서 앱이 남긴 출력을 확인하세요",
        "smoke_skipped": "하지 않음({why})",
        "smoke_note": "시작 테스트는 앱을 켰다가 다시 끕니다. 이때 꺼지는 것은 pyi-doctor가 끈 것이며 튕긴 것이 "
                      "아닙니다. 여기에 '실패'라고 나올 때만 문제입니다.",
        "install_failed": "설치 실패",
        "risk_low": "백신 오탐 위험: 낮음",
        "risk_medium": "백신 오탐 위험: 보통 - '다음에 할 일' 참고",
        "risk_high": "백신 오탐 위험: 높음 - '다음에 할 일' 참고",
        "note": "결과는 규칙에 따른 점검이며 보장이 아닙니다. 나눠 주기 전에 다른 PC에서 실행해 보세요.",
        "error": "PyInstaller 오류",
        "missing_title": "앱이 쓰는 패키지가 설치되어 있지 않습니다.",
        "optional_title": "앱이 있으면 쓰는 패키지가 설치되어 있지 않습니다.",
        "optional": "앱이 {pkgs}을(를) 불러오려고 하는데 이 파이썬에 없습니다. exe에는 이 파이썬에 있는 것만 "
                    "들어가므로, 앱에서 이 패키지를 쓰는 기능은 exe에서 동작하지 않을 수 있습니다. 아래 버튼으로 "
                    "설치하거나, 만들기 버튼을 다시 누르면 없는 채로 만듭니다.",
        "missing": "앱이 {pkgs}을(를) 불러오는데 이 파이썬에 없습니다. 아래 버튼으로 설치하면 바로 이어서 만듭니다.",
        "locked": "여러 번 다시 시도했지만 파일이 계속 사용 중이었습니다(대개 백신이나 OneDrive). 전에 만든 프로그램과 "
                  "그 폴더를 연 창을 닫고 버튼을 다시 누르세요.",
        "guessed": "찾은 설정",
        "entry": "시작 파일",
        "icon": "아이콘",
        "no_icon": "없음 (기본 아이콘)",
        "lang": "English",
        "advanced": "고급",
        "shortcut": "바탕화면 바로가기 만들기",
        "shortcut_done": "바로가기를 만들었습니다: {path}",
        "shortcut_failed": "바로가기를 만들지 못했습니다",
    },
}

# action kind -> plain text (format with {value})
PLAIN: Dict[str, Dict[str, str]] = {
    "en": {
        "install_package": "The package '{value}' is missing on this computer. Install it (button below) and try again.",
        "add_hidden_import": "Python module '{value}' was not included. Turn on automatic fixing and try again.",
        "add_data": "A file your app needs was not included ({value}). Turn on automatic fixing and try again.",
        "fix_data_path": "Your code opens '{value}' from the current folder. Load it relative to the program's folder.",
        "native_dependency": "A DLL could not be loaded. The Visual C++ runtime or another library may be missing.",
        "qt_platform_plugin": "Qt's window plugin was not included, so the program may not open. Check that "
                              "'{value}' works in this Python (reinstall it if needed) and build again.",
        "build_error": "The build failed. Press 'Show details' to see the error.",
        "install_inno_setup": "The setup wizard (installer) could not be made because Inno Setup was not available. "
                              "The portable program was still made.",
        "compile_on_windows": "The setup wizard (installer) can only be made on Windows.",
        "set_app_id": "Before the first release, save the settings once (Advanced tab, 'Save settings') so updates "
                      "replace the old version.",
        "save_settings": "Settings were guessed. Save them in the Advanced tab to keep them.",
        "defender_detection": "Microsoft Defender flagged a file. Use av-submission-notes.txt in the result folder "
                              "to report a false positive.",
        "license_unknown": "Some packages have no license information. Check THIRD_PARTY_LICENSES.txt.",
    },
    "ko": {
        "install_package": "이 컴퓨터에 '{value}' 패키지가 없습니다. 아래 버튼으로 설치하고 다시 시도하세요.",
        "add_hidden_import": "파이썬 모듈 '{value}'이(가) 빠졌습니다. 자동으로 고치기를 켜고 다시 시도하세요.",
        "add_data": "앱에 필요한 파일이 빠졌습니다({value}). 자동으로 고치기를 켜고 다시 시도하세요.",
        "fix_data_path": "코드가 '{value}'를 현재 폴더 기준으로 엽니다. 프로그램 폴더 기준 경로로 바꿔야 합니다.",
        "native_dependency": "DLL을 불러오지 못했습니다. Visual C++ 런타임 등 다른 라이브러리가 없을 수 있습니다.",
        "qt_platform_plugin": "Qt 창 플러그인이 빠져서 프로그램이 열리지 않을 수 있습니다. 이 파이썬에서 '{value}'가 "
                              "정상 동작하는지 확인하고(필요하면 다시 설치) 다시 빌드하세요.",
        "build_error": "빌드에 실패했습니다. '자세히 보기'로 오류를 확인하세요.",
        "install_inno_setup": "Inno Setup을 쓸 수 없어 설치 마법사는 만들지 못했습니다. 포터블 프로그램은 만들어졌습니다.",
        "compile_on_windows": "설치 마법사는 윈도우에서만 만들 수 있습니다.",
        "set_app_id": "첫 배포 전에 설정을 한 번 저장하세요(고급 탭의 'Save settings'). 그래야 업데이트가 이전 버전을 덮어씁니다.",
        "save_settings": "설정을 추정했습니다. 고급 탭의 'Save settings'로 저장하면 다음에도 그대로 씁니다.",
        "defender_detection": "Microsoft Defender가 파일을 탐지했습니다. 결과 폴더의 av-submission-notes.txt로 "
                              "오탐 신고를 할 수 있습니다.",
        "license_unknown": "라이선스 정보가 없는 패키지가 있습니다. THIRD_PARTY_LICENSES.txt를 확인하세요.",
    },
}

FACTOR_PLAIN = {
    "en": {
        "onefile": "Single-file exe files are flagged more often; share the setup or zip file when you can.",
        "unsigned": "The program is not signed. A code-signing certificate usually helps most against false alarms.",
        "default_icon": "Give the program its own icon (.ico) - the default PyInstaller icon is shared by many files.",
        "upx": "UPX compression is on; turning it off lowers the risk.",
        "no_version_info": "The program has no version information.",
        "sensitive_modules": "The app uses modules (keyboard hooks, screen capture, ...) that antivirus programs "
                             "look at closely.",
    },
    "ko": {
        "onefile": "exe 하나짜리 파일이 더 자주 탐지됩니다. 가능하면 설치 파일이나 zip을 나눠 주세요.",
        "unsigned": "프로그램에 서명이 없습니다. 코드 서명 인증서가 오탐을 줄이는 데 보통 가장 효과적입니다.",
        "default_icon": "프로그램 전용 아이콘(.ico)을 넣으세요. PyInstaller 기본 아이콘은 많은 파일이 같이 씁니다.",
        "upx": "UPX 압축이 켜져 있습니다. 끄면 위험이 낮아집니다.",
        "no_version_info": "프로그램에 버전 정보가 없습니다.",
        "sensitive_modules": "백신이 눈여겨보는 모듈(키보드 후킹, 화면 캡처 등)을 씁니다.",
    },
}

FILE_HINTS = {
    "en": {"setup": "installer - best for sharing", "portable": "portable zip - unzip and run",
           "single": "single exe file"},
    "ko": {"setup": "설치 파일 - 나눠 주기에 가장 좋음", "portable": "포터블 zip - 압축 풀고 실행",
           "single": "exe 파일 하나"},
}


def default_lang() -> str:
    """'ko' when the system language is Korean (or PYI_DOCTOR_LANG=ko), otherwise 'en'."""
    env = os.environ.get("PYI_DOCTOR_LANG", "").lower()
    if env in TEXTS:
        return env
    try:
        loc = locale.getlocale()[0] or ""
    except (ValueError, TypeError):
        loc = ""
    if not loc and sys.platform == "win32":
        try:
            import ctypes

            lcid = ctypes.windll.kernel32.GetUserDefaultUILanguage()  # type: ignore[attr-defined]
            loc = "ko" if lcid & 0x3FF == 0x12 else ""
        except Exception:  # noqa: BLE001
            loc = ""
    return "ko" if loc.lower().startswith(("ko", "korean")) else "en"


def t(key: str, lang: str, **kw) -> str:
    text = TEXTS.get(lang, TEXTS["en"]).get(key) or TEXTS["en"].get(key, key)
    return text.format(**kw) if kw else text


def describe(project, lang: str, icon: Optional[str] = None) -> List[str]:
    """What was found about the app, one line each (``icon``: name shown instead of the project's icon)."""
    name = icon or (project.icon_path.name if project.icon_path else None)
    return [f"{t('entry', lang)}: {project.entry_path.name}", f"{t('icon', lang)}: {name or t('no_icon', lang)}"]


_STEP_RE = re.compile(r"^\[(OK|WARNING|FAILED|SKIPPED)\s*\]\s+(\w+):")


def progress_from_log(line: str, done: List[str]) -> Optional[float]:
    """Update ``done`` from a build log line; returns the new fraction (0..1) or ``None``."""
    m = _STEP_RE.match(line.strip())
    if not m:
        return None
    name = m.group(2)
    if name not in done:
        done.append(name)
    if name == "release":
        return 1.0
    known = [s for s in STEP_ORDER if s in done]
    return min(0.95, len(known) / (len(STEP_ORDER) - 2))


def _file_hint(name: str, lang: str) -> Optional[str]:
    n = name.lower()
    h = FILE_HINTS.get(lang, FILE_HINTS["en"])
    if n.endswith("-setup.exe") or "_setup" in n:
        return h["setup"]
    if n.endswith(".zip") and "portable" in n:
        return h["portable"]
    if n.endswith(".exe"):
        return h["single"]
    return None


def result_view(report, project, lang: str, applied=None) -> Dict[str, object]:
    """Plain result: ``{"ok", "title", "files": [(name, hint)], "todo": [..], "fixed": [..], "risk", "install": [..]}``."""
    from .actions import actions_for

    plain = PLAIN.get(lang, PLAIN["en"])
    fplain = FACTOR_PLAIN.get(lang, FACTOR_PLAIN["en"])
    files: List[Tuple[str, str]] = []
    rel = report.step("release")
    for name in (rel.data.get("files") if rel else []) or []:
        hint = _file_hint(name, lang)
        if hint:
            files.append((name, hint))
    files.sort(key=lambda x: 0 if x[0].lower().endswith("setup.exe") else (1 if x[0].endswith(".zip") else 2))
    todo: List[str] = []
    install: List[str] = []
    for a in actions_for(report, project):
        if a.kind == "antivirus_risk":
            text = fplain.get(str(a.value))
            if text and text not in todo:
                todo.append(text)
            continue
        if a.kind == "install_package" and a.value:
            install.append(str(a.value))
        text = plain.get(a.kind)
        if text:
            text = text.format(value=a.value if a.value is not None else "")
        elif a.kind in ("rerun_smoke", "note"):
            continue
        else:
            text = a.text
        if text not in todo:
            todo.append(text)
    from .summary import error_lines

    err = error_lines(report, 6)
    from .portable import is_lock_error

    port = report.step("portable")
    if not report.ok and is_lock_error("\n".join(err) + " " + (port.message if port else "")):
        todo.insert(0, t("locked", lang))
    if project is not None:
        from .autodetect import relaunch_lines

        try:
            hits = relaunch_lines(project.entry_path) if project.entry_path.is_file() else []
        except OSError:
            hits = []
        if hits:
            line_word = "번째 줄" if lang == "ko" else ""
            where = ", ".join((f"{n} {ln}{line_word}" if lang == "ko" else f"{n} line {ln}") for n, ln in hits[:3])
            todo.insert(0, t("relaunch", lang, where=where))
    diag = report.step("diagnose")
    risk = None
    if diag and diag.data.get("results"):
        worst = max(r["score"] for r in diag.data["results"])
        risk = t("risk_low" if worst < 25 else ("risk_medium" if worst < 50 else "risk_high"), lang)
    return {
        "ok": report.ok,
        "smoke": smoke_lines(report, lang),
        "error": err,
        "title": t("ok_title" if report.ok else "fail_title", lang),
        "files": files,
        "todo": todo[:6],
        "fixed": [f"{a.key} += {a.value}" for a in (applied or [])],
        "risk": risk,
        "install": sorted(set(install)),
    }


_SMOKE_WHY = {
    "en": {"exit": "the app closed {secs}s after it started (exit code {code})",
           "dialog": "an error window appeared: {text}",
           "printed": "the app kept running but printed an error",
           "error": "{text}"},
    "ko": {"exit": "앱이 켜진 지 {secs}초 만에 꺼졌습니다(종료 코드 {code})",
           "dialog": "오류 창이 떴습니다: {text}",
           "printed": "앱은 켜져 있었지만 오류를 출력했습니다",
           "error": "{text}"},
}
_KIND = {"en": {"onedir": "portable", "onefile": "single exe"}, "ko": {"onedir": "포터블", "onefile": "exe 하나짜리"}}


def smoke_lines(report, lang: str) -> List[str]:
    """One plain line per start-tested exe: passed (and why the app closed) or failed (and why)."""
    step = report.step("smoke") if report is not None else None
    if step is None:
        return []
    if step.status == "skipped":
        return [t("smoke_skipped", lang, why=step.message)] if "disabled" not in step.message else []
    why = _SMOKE_WHY.get(lang, _SMOKE_WHY["en"])
    kinds = _KIND.get(lang, _KIND["en"])
    out = []
    for r in step.data.get("results") or []:
        label = kinds.get(r.get("target"), r.get("target") or "")
        st = r.get("status")
        if st == "passed-alive":
            text = t("smoke_alive", lang, secs=f"{r.get('duration', 0):.0f}")
        elif st == "passed-exit":
            text = t("smoke_exit", lang, code=r.get("exit_code"))
        else:
            msg = r.get("message") or ""
            if msg.startswith("error dialog shown"):
                reason = why["dialog"].format(text=msg.split(":", 1)[-1].strip().strip("'\""))
            elif r.get("exit_code") is not None:
                reason = why["exit"].format(secs=f"{r.get('duration', 0):.0f}", code=r.get("exit_code"))
            elif "printed an error" in msg:
                reason = why["printed"]
            else:
                reason = why["error"].format(text=msg)
            text = t("smoke_failed", lang, why=reason)
        out.append(f"{label}: {text}" if label else text)
    return out


CHECK_PLAIN = {
    "en": {
        "pyinstaller": "PyInstaller is not installed in the Python that runs pyi-doctor. Install it with the button "
                       "below.",
        "entry": "The start file could not be found or has a syntax error: {message}",
        "add_data": "A file listed in the settings is missing: {message}",
        "icon": "The icon file is not usable: {message}",
    },
    "ko": {
        "pyinstaller": "pyi-doctor를 실행하는 파이썬에 PyInstaller가 설치되어 있지 않습니다. 아래 버튼으로 설치하세요.",
        "entry": "시작 파일을 찾을 수 없거나 문법 오류가 있습니다: {message}",
        "add_data": "설정에 적힌 파일이 없습니다: {message}",
        "icon": "아이콘 파일을 쓸 수 없습니다: {message}",
    },
}


def shared_folder(project) -> Optional[str]:
    """The folder when the project folder is the home, desktop, downloads or documents folder."""
    from pathlib import Path

    from .autodetect import is_shared_folder

    root = Path(project.root).resolve()
    return str(root) if is_shared_folder(root) else None


def _imports(project):
    """``(required, optional)`` top-level modules the entry script imports; optional = inside ``try``."""
    import ast
    from pathlib import Path

    entry = Path(project.entry_path)
    try:
        tree = ast.parse(entry.read_bytes(), str(entry))
    except (OSError, SyntaxError, ValueError):
        return set(), set()
    in_try = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Try):
            for sub in node.body:
                for n in ast.walk(sub):
                    in_try.add(id(n))
    req, opt = set(), set()
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names = [node.module.split(".")[0]]
        (opt if id(node) in in_try else req).update(names)
    return req, opt - req


def _not_installed(project, mods) -> List[str]:
    from pathlib import Path

    from .actions import PIP_NAMES

    entry = Path(project.entry_path)
    local = {p.stem for p in entry.parent.glob("*.py*")} | {p.name for p in entry.parent.iterdir() if p.is_dir()}
    std = set(getattr(sys, "stdlib_module_names", ())) | set(sys.builtin_module_names)
    from ._env import find

    check = [m for m in sorted(mods)
             if not (m in std or m in local or m == "__future__" or not m.isidentifier())]
    # a fresh interpreter: what PyInstaller sees, including packages installed after this window started
    found = find(check)
    out = [PIP_NAMES.get(m, m) for m in check if found.get(m) is False]
    return sorted(set(out))


# packages whose import loads cv2 (the app may never import cv2 itself)
_CV2_USERS = {"cv2", "mediapipe", "ultralytics", "supervision", "imutils", "albumentations", "insightface",
              "face_recognition", "deepface", "easyocr", "paddleocr", "rembg", "cvzone"}


def uses_opencv(project) -> bool:
    """The entry script imports cv2 or a package that loads it."""
    req, opt = _imports(project)
    return bool((req | opt) & _CV2_USERS)


def missing_imports(project) -> List[str]:
    """pip names of packages the entry script imports (outside try/except) that this Python cannot find."""
    req, _ = _imports(project)
    return _not_installed(project, req)


def missing_optional(project) -> List[str]:
    """pip names of packages imported inside ``try`` (used when present) that this Python cannot find.

    PyInstaller bundles what the building Python has, so the exe runs without these features
    (for example a virtual camera or a background filter), with no error at build time.
    """
    _, opt = _imports(project)
    if sys.platform == "win32":
        skip = {"fcntl", "termios", "pwd", "grp", "resource", "posix", "AppKit", "Foundation", "objc", "gi", "dbus"}
    else:
        skip = {"winreg", "msvcrt", "_winapi", "win32api", "win32con", "win32gui", "win32com", "pywintypes",
                "pythoncom", "wmi", "comtypes", "pygrabber", "winsound", "ctypes"}
    return _not_installed(project, {m for m in opt if m not in skip})


def optional_view(pkgs: List[str], lang: str) -> Dict[str, object]:
    return {"ok": False, "title": t("optional_title", lang), "files": [], "fixed": [], "risk": None,
            "todo": [t("optional", lang, pkgs=", ".join(pkgs))], "install": list(pkgs)}


def _safe_stem(project) -> str:
    stem = re.sub(r"[^\w\-]+", "_", project.entry_path.stem).strip("_")
    return stem or "app"


def missing_view(pkgs: List[str], lang: str) -> Dict[str, object]:
    return {"ok": False, "title": t("missing_title", lang), "files": [], "fixed": [], "risk": None,
            "todo": [t("missing", lang, pkgs=", ".join(pkgs))], "install": list(pkgs)}


def failed_checks_view(checks, lang: str) -> Dict[str, object]:
    """Plain view of pre-build checks that would stop the build."""
    todo = []
    install = []
    plain = CHECK_PLAIN.get(lang, CHECK_PLAIN["en"])
    for c in checks:
        if c.name in plain:
            line = plain[c.name].format(message=c.message)
        else:
            line = c.message + (f" -> {c.fix}" if c.fix else "")
        todo.append(line)
        if c.name == "pyinstaller":
            install.append("pyinstaller")
    return {"ok": False, "title": t("stopped_title", lang), "files": [], "todo": todo, "fixed": [], "risk": None,
            "install": install}


def pip_install_command(packages: List[str]) -> List[str]:
    """Install ``packages`` into the Python that runs pyi-doctor (the one used for building)."""
    safe = [p for p in packages if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._\-\[\]]*", p)]
    return [sys.executable, "-m", "pip", "install", *safe]


def pip_install(packages: List[str], timeout: float = 900) -> Tuple[bool, str]:
    cmd = pip_install_command(packages)
    if len(cmd) == 4:  # nothing valid to install
        return False, "no valid package name"
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
                              stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, str(exc)
    out = (proc.stdout or b"").decode("utf-8", "replace")
    lines = out.strip().splitlines()
    if proc.returncode != 0:
        return False, "\n".join(_pip_reason(lines))
    from ._env import find, fix_opencv, refresh

    refresh()
    tail = lines[-3:]
    # mediapipe and others pull another OpenCV package next to the installed one; keep only one
    changed, cv_log = fix_opencv()
    if cv_log:
        tail.append(cv_log)
    from .actions import PIP_NAMES

    module_of = {v.lower(): k.split(".")[0] for k, v in PIP_NAMES.items()}
    mods = {}
    for p in cmd[4:]:
        base = p.split("[", 1)[0]
        m = module_of.get(base.lower(), base)
        if m.isidentifier():  # import name known; others (opencv-contrib-python, ...) are not checked
            mods[p] = m
    found = find(mods.values())
    lost = [p for p, m in mods.items() if found.get(m) is False and p.lower() != "pyinstaller"]
    if lost:
        tail.append(f"pip finished, but {sys.executable} still cannot import {', '.join(lost)}")
        return False, "\n".join(tail)
    return True, "\n".join(tail)


def _pip_reason(lines: List[str]) -> List[str]:
    """The lines of failed pip output that say why (no matching wheel, no network, ...), else the last ones."""
    keys = ("No matching distribution", "Could not find a version", "requires a different Python",
            "Failed to establish", "Permission denied", "Access is denied", "error:", "ERROR:")
    why = [x.strip() for x in lines if any(k in x for k in keys)]
    if any("No matching distribution" in x or "Could not find a version" in x or "different Python" in x
           for x in why):
        why.append(f"(no build of it for Python {sys.version_info[0]}.{sys.version_info[1]} on this system; "
                   "build with another Python: pyi-doctor build --python 3.12)")
    return (why or lines)[-5:]


def prepare_icon(picture, project_root) -> "Path":
    """An .ico inside the project folder from ``picture`` (.ico copied in, other pictures converted).

    Raises :class:`pyi_doctor.icon.NeedsPillow` when Pillow is needed.
    """
    import shutil
    from pathlib import Path

    from .icon import to_ico

    src = Path(picture).expanduser().resolve()
    root = Path(project_root).resolve()
    inside = root in src.parents
    if src.suffix.lower() == ".ico":
        ico = to_ico(src)  # validates
        if inside:
            return ico
        dst = root / src.name
        shutil.copyfile(ico, dst)
        return dst
    return to_ico(src, (src.parent if inside else root) / (src.stem + ".ico"))


def save_easy_settings(project, onefile: bool = False) -> "Path":
    """Keep the current settings in ``<project>/pyproject.toml`` ([tool.pyi-doctor]; fixed app_id on first save)."""
    from pathlib import Path

    from .config import _load_toml
    from .fix import save_settings
    from .gui import write_settings

    path = Path(project.root) / "pyproject.toml"
    if path.is_file() and "pyi-doctor" in _load_toml(path).get("tool", {}):
        values = {"name": project.name, "version": project.version, "console": bool(project.console),
                  "onefile": bool(onefile)}
        if project.publisher:
            values["publisher"] = project.publisher
        if project.icon_path:
            try:
                values["icon"] = project.icon_path.resolve().relative_to(Path(project.root).resolve()).as_posix()
            except ValueError:
                values["icon"] = str(project.icon_path)
        return save_settings(path, values)
    return write_settings({"onefile": bool(onefile)}, project)
