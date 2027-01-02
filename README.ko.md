<img src="https://raw.githubusercontent.com/sjw0328/pyi-doctor/main/docs/banner.svg" width="100%" alt="pyi-doctor. Python script to Windows app.">

<div align="center">

**파이썬 스크립트를 나눠 줄 수 있는 프로그램으로 만듭니다. Windows·macOS·Linux에서 창으로 간단하게.<br>백신 오탐의 흔한 원인도 함께 점검합니다.**

만든 사람 [Juwon Seo (서주원)](https://github.com/sjw0328) · [API 문서](https://sjw0328.github.io/pyi-doctor/) · [English](https://github.com/sjw0328/pyi-doctor/blob/main/README.md) · [Changelog](https://github.com/sjw0328/pyi-doctor/blob/main/CHANGELOG.md)

[![PyPI](https://img.shields.io/pypi/v/pyi-doctor?style=flat-square&color=111111)](https://pypi.org/project/pyi-doctor/)
[![Python](https://img.shields.io/pypi/pyversions/pyi-doctor?style=flat-square&color=111111)](https://pypi.org/project/pyi-doctor/)
[![Downloads](https://static.pepy.tech/personalized-badge/pyi-doctor?period=total&units=INTERNATIONAL_SYSTEM&left_color=GREY&right_color=BLACK&left_text=downloads)](https://pepy.tech/projects/pyi-doctor)
[![License: MIT](https://img.shields.io/badge/License-MIT-111111?style=flat-square)](https://github.com/sjw0328/pyi-doctor/blob/main/LICENSE)
[![MCP server](https://img.shields.io/badge/MCP%20server-Glama-111111?style=flat-square)](https://glama.ai/mcp/servers/sjw0328/pyi-doctor)
[![Ask DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/sjw0328/pyi-doctor)

</div>

<table>
<tr>
<td width="200" align="center"><h3>12K+</h3>PyPI 다운로드</td>
<td width="200" align="center"><h3>3.9–3.15</h3>파이썬</td>
<td width="200" align="center"><h3>GUI</h3>+ 명령줄, 라이브러리</td>
<td width="200" align="center"><h3>3개</h3>Windows, macOS, Linux</td>
<td width="200" align="center"><h3>MIT</h3>라이선스</td>
</tr>
</table>

```bash
pip install pyi-doctor
pyi-doctor
```

창이 열립니다. 설정 파일 없이 세 단계면 됩니다.

1. **앱 고르기**: `.py` 파일이나 폴더를 고릅니다.
2. **설정 확인**: 이름, 아이콘, 버전을 봅니다. 추정할 수 있는 값은 미리 채워집니다.
3. ***프로그램 만들기*를 누릅니다.**

<img src="https://raw.githubusercontent.com/sjw0328/pyi-doctor/main/docs/gui-easy-ko.png" width="720" alt="빌드가 끝난 pyi-doctor의 쉬운 빌드 탭. 앱 고르기, 설정 확인, 만들기, 결과 순서로 보입니다.">

끝나면 나눠 줄 파일, 앱이 켜졌는지, 백신 오탐 위험 정도, 다음에 할 일을 쉬운 말로 알려 줍니다. 시작 테스트에서 빠진 모듈이나 데이터 파일이 나오면 채울 수 있는 것은 채워 넣고 다시 빌드합니다. 창은 한국어와 영어를 지원합니다.

## 운영체제별로 되는 것

<table>
<tr>
<th width="280" align="left"></th>
<th width="240" align="left">Windows</th>
<th width="240" align="left">macOS</th>
<th width="240" align="left">Linux</th>
</tr>
<tr><td>창(GUI), 명령줄, 라이브러리</td><td>됨</td><td>됨</td><td>됨</td></tr>
<tr><td>지금 쓰는 운영체제용 앱</td><td>됨</td><td>됨</td><td>됨</td></tr>
<tr><td>Windows exe</td><td>됨</td><td>실험 기능(고급 탭 또는 <code>--target win</code>)</td><td>실험 기능(고급 탭 또는 <code>--target win</code>)</td></tr>
<tr><td>설치 마법사(Inno Setup)</td><td>됨</td><td>스크립트(<code>.iss</code>)만 생성</td><td>스크립트(<code>.iss</code>)만 생성</td></tr>
<tr><td>exe 백신 오탐 위험 점검</td><td>됨</td><td>됨</td><td>됨</td></tr>
<tr><td>Microsoft Defender 검사</td><td>됨</td><td>안 됨</td><td>안 됨</td></tr>
</table>

창은 tkinter를 씁니다. python.org의 Windows·macOS 설치본에는 들어 있고, Debian/Ubuntu에서는 `python3-tk`를 설치해야 합니다. 자동 테스트는 Windows와 Linux에서 돌고, macOS에서는 Windows exe 빌드만 확인합니다.

## 백신 오탐 점검

PyInstaller로 만든 앱은 문제가 없어도 백신에 걸리는 경우가 있습니다. 빌드할 때마다 UPX 압축, 빠진 버전 정보, 기본 부트로더처럼 흔히 거론되는 위험 요인을 점검하고, 무엇을 바꾸면 되는지 함께 보여 줍니다. **Diagnose** 탭에서는 다른 `.exe`도 점검할 수 있습니다. 선택 기능인 VirusTotal 조회는 어떤 엔진이 탐지했는지와 오탐 신고처를 보여 줍니다.

이 점검은 규칙 기반입니다. 백신의 판정을 예측하지 않으며, 점수가 낮아도 탐지될 수 있습니다.

### 실제 사례

PyInstaller 앱이 Windows Defender에 걸린다는 공개 제보에 pyi-doctor 관리자가 `diagnose`가 점검하는 요인을 알려 주었고, 이후 해당 프로젝트가 빌드를 바꾼 사례입니다.

**[ForeverLink](https://github.com/hubeiqiao/foreverlink)** ([이슈 #8](https://github.com/hubeiqiao/foreverlink/issues/8))

- 문제: 설치 파일이 `Behavior:Win32/Execution.A!ml`로 탐지됨
- 바꾼 것: 부트로더 직접 컴파일, UPX 끔 유지, 윈도우 버전 정보 추가. [v0.4.31](https://github.com/hubeiqiao/foreverlink/releases/tag/v0.4.31) 릴리스 커밋에 윈도우 빌드 변경이 이 제안을 따랐다고 적혀 있음
- 결과: 배포됨. 이후 탐지 결과는 아직 올라오지 않음

**[Overwatch-YapTracker](https://github.com/6uhrmittag/Overwatch-YapTracker)** ([이슈 #738](https://github.com/6uhrmittag/Overwatch-YapTracker/issues/738), [PR #743](https://github.com/6uhrmittag/Overwatch-YapTracker/pull/743))

- 문제: Defender가 exe를 삭제했고, 이전 빌드는 `Trojan:Win32/Bearfoos.A!ml`로 격리됨
- 바꾼 것: 버전 정보 추가, UPX 명시적으로 끔, 부트로더 직접 컴파일(프로젝트가 이미 검토 중이던 방법)
- 결과: 새 빌드의 VirusTotal 결과가 exe 1/69(Microsoft 미탐지), 설치 파일 0/66. 하루 사용 중 Defender 탐지 없음

<sub>2026년 12월 27일 기준입니다. 조언을 반영한 사례이며, 해당 프로젝트가 pyi-doctor를 실행해 쓴다는 뜻이나 보증을 뜻하지 않습니다. 결과는 앱마다 다릅니다. [다른 제보](https://github.com/Werseter/umadump/issues/12)에서는 버전 정보 추가만으로 탐지가 사라지지 않았습니다. 등재·삭제 요청: [이슈](https://github.com/sjw0328/pyi-doctor/issues)</sub>

## 명령줄과 라이브러리

창 없이도 같은 작업을 할 수 있습니다.

```bash
pyi-doctor build main.py        # 설정 없이 바로: 진입 스크립트·이름·아이콘·창/콘솔 여부를 추정
pyi-doctor build --fix --write  # 실행 테스트에서 빠진 hidden_imports / add_data를 채워 다시 빌드하고 저장
pyi-doctor diagnose MyApp.exe   # 백신 오탐 위험 요인
pyi-doctor inspect MyApp.exe    # exe에 무엇이 들어 있는지 실행하지 않고 확인
pyi-doctor scan MyApp.exe       # VirusTotal 결과와 엔진별 오탐 신고처
```

```python
from pyi_doctor import Project, build_all

project = Project(entry="main.py", name="MyApp", version="1.0.0", publisher="Me")
report = build_all(project, log=print)
print(report.ok)
```

결과물은 `dist/release/`에 모입니다: 포터블 zip, 단일 exe(선택), 설치 프로그램(Windows), SBOM, 라이선스 고지, SHA256 체크섬, 오탐 신고용 문안, 리포트.

AI 코딩 에이전트는 압축 JSON이나 MCP 서버(도구 8개)로 쓸 수 있습니다. [자세한 사용법](#자세한-사용법)을 참고하세요.

## 하는 일

<table>
<tr>
<th width="300" align="left">단계</th>
<th width="700" align="left">내용</th>
</tr>
<tr><td>포터블 빌드</td><td>PyInstaller <b>onedir</b> 빌드(기본). <code>--noupx</code>, Windows 버전 정보, 아이콘 적용. <b>onefile</b> 빌드 선택 가능</td></tr>
<tr><td>설치 프로그램</td><td>Inno Setup 스크립트 생성(업그레이드용 고정 AppId, 기본 사용자별 설치, 시작 메뉴·선택형 바탕화면 바로가기, 제거 프로그램, 한/영 등 다국어) 후 컴파일. 윈도우에 Inno Setup이 없으면 고정 버전을 캐시에 먼저 내려받음(요구 사항 참고)</td></tr>
<tr><td>스모크 테스트</td><td>빌드 결과를 임시 폴더로 복사하고 파이썬 관련 환경 변수·경로를 뺀 상태로 실행. 누락 모듈·데이터 파일·DLL 오류를 찾아 힌트 제시. Windows에서는 앱을 최소화한 채(포커스 없이) 켜고(<code>pyi-doctor smoke --show</code>로 보이게 실행), <code>smoke_timeout</code>초 뒤에도 실행 중이면 테스트가 일부러 끄고 통과로 봅니다. 빌드 중에 창이 켜졌다 꺼지는 것은 이 테스트이며 튕긴 것이 아닙니다</td></tr>
<tr><td>자동 수정</td><td><code>--fix</code>: 빠졌다고 나온 모듈이 빌드 환경에 설치돼 있으면 <code>hidden_imports</code>에, 빠진 번들 파일이 프로젝트 폴더에 있으면 <code>add_data</code>에, DLL이 빠진 패키지는 <code>collect_all</code>에 넣고 다시 빌드(최대 4번). <code>--write</code>는 추가한 값을 <code>pyproject.toml</code>에 저장</td></tr>
<tr><td>네이티브 라이브러리</td><td>앱이 불러오는 패키지가 실행 중에 자기 폴더의 DLL을 직접 불러오고 PyInstaller 훅이 없으면(예: <code>mediapipe</code>) 자동으로 통째로 넣습니다(<code>--collect-all</code>). 빌드 뒤에도 빠진 라이브러리가 있으면 알려 줍니다(휴리스틱).</td></tr>
<tr><td>multiprocessing</td><td>모든 빌드에 작은 런타임 훅을 넣어, <code>multiprocessing</code> 자식 프로세스(라이브러리가 만든 것 포함)가 앱을 다시 띄우지 않고 맡은 작업만 하게 합니다. 앱에 <code>freeze_support()</code>가 없어도 됩니다.</td></tr>
<tr><td>백신 오탐 진단</td><td>PE 파일을 순수 파이썬으로 읽어 흔히 거론되는 위험 요인(UPX, onefile, 버전 정보 없음, 서명 없음, 기본 부트로더, 쓰기+실행 섹션, 악성 도구에도 흔한 모듈(키보드 후킹, 브라우저 쿠키 접근, 화면 캡처), 기본 아이콘)을 점수화. Windows에서는 로컬 Microsoft Defender 명령줄 검사(치료 없이) 가능</td></tr>
<tr><td>번들 확인</td><td>어떤 OS에서 만든 PyInstaller exe든 실행하지 않고 안의 아카이브를 읽어 Python 버전, 진입 스크립트, 포함된 모듈·바이너리·데이터 파일, 큰 항목을 보여 줌. <code>compare</code>는 두 빌드의 차이를 보여 줌</td></tr>
<tr><td>라이선스·SBOM</td><td>PyInstaller TOC 파일에서 포함된 모듈을 찾아 설치된 패키지와 연결하고 <code>THIRD_PARTY_LICENSES.txt</code>(exe 옆과 설치 프로그램에도 포함)와 CycloneDX SBOM 작성</td></tr>
<tr><td>서명 (선택, 실험 기능)</td><td><code>--sign</code>: 설치 프로그램을 만들기 전에 exe에, 그 뒤 설치 프로그램에 서명. Windows는 <code>signtool</code>(.pfx, 인증서 저장소, Azure Artifact Signing), 리눅스·맥은 <code>osslsigncode</code>(.pfx). 인증서는 사용자가 준비</td></tr>
<tr><td>VirusTotal (선택)</td><td><code>scan</code> / <code>--virustotal lookup</code>: SHA-256 해시로 조회해 어떤 엔진이 탐지했는지와 엔진별 오탐 신고처를 보여 줌. <code>--upload</code>는 VirusTotal이 모르는 파일을 업로드</td></tr>
<tr><td>릴리스 정리</td><td>파일 수집, <code>SHA256SUMS.txt</code>, 리포트, 오탐 신고 문안 작성. 선택 시 GitHub CLI(<code>gh</code>)로 GitHub Release에 업로드</td></tr>
</table>

onedir 빌드만 필수이고, 나머지 단계는 각자 상태를 기록하므로 도구 하나가 없어도(예: Inno Setup) 나머지는 계속 진행됩니다.

briefcase·pyship 같은 도구는 "배포" 자체에 초점을 둡니다. pyi-doctor는 창으로 하는 간단한 빌드에, PyInstaller로 배포한 뒤 자주 생기는 문제("내 PC에서만 된다", "Windows Defender가 트로이목마라고 한다", "어떤 라이선스를 재배포하고 있는지 모른다") 점검을 합쳤습니다.

## 만든 이유

한국의 학생 개발자가 직접 만든 PyInstaller 앱이 계속 백신에 오탐되는 것이 불편해서, AI 코딩 도구의 도움을 받아 만들었습니다.

## 설치

```bash
pip install pyi-doctor
```

요구 사항: Python 3.9~3.15. 설치 프로그램 단계는 Windows와 Inno Setup이 필요하며, 없으면 `build`가 공식 GitHub 릴리스에서 내려받습니다(`--no-inno-download`로 끔). Inno Setup은 자체 라이선스를 따릅니다.

<details>
<summary><b>요구 사항 자세히</b></summary>
<br>

요구 사항: Python 3.9~3.15, PyInstaller 6+(의존성으로 설치. 최소 버전은 파이썬에 따라 3.13은 6.10, 3.14는 6.15, 3.15는 6.21). Python 3.16 프리릴리스(3.16.0a2로 확인)는 PyInstaller의 `Requires-Python` 제한으로 pip가 설치를 거부합니다. 그래서 3.16에서는 `pip install pyi-doctor`가 PyInstaller 없이 설치되고, 첫 빌드 때 `pip install --ignore-requires-python`으로 자동 설치합니다(pip가 없으면 `ensurepip`로 추가). 3.16 이상에서는 `build`가 기본으로 Python 3.14로 빌드합니다(필요하면 uv로 내려받으며, exe에는 3.14가 들어갑니다). 지금 파이썬을 그대로 쓰려면 `--no-python-switch`를 붙이세요. `pyi-doctor check`가 경고로 알리며, 프리릴리스 파이썬으로 만든 빌드는 배포용으로 권장하지 않습니다. 설치 프로그램 단계는 Windows와 [Inno Setup](https://jrsoftware.org/isinfo.php) 6.3 이상이 필요합니다. Inno Setup은 동봉하지 않습니다. 설치된 사본(`PYI_DOCTOR_ISCC`, `PATH`, Inno Setup 6/7 기본 폴더)을 찾지 못하면 `build`가 공식 [jrsoftware/issrc GitHub 릴리스](https://github.com/jrsoftware/issrc/releases)에서 Inno Setup 7.1.1 설치 파일을 내려받아 pyi-doctor에 고정된 SHA-256 값과 비교한 뒤, 포터블·현재 사용자 모드(`/VERYSILENT /CURRENTUSER /PORTABLE=1`)로 pyi-doctor 캐시(`~/.cache/pyi-doctor/inno-setup`, 또는 `PYI_DOCTOR_CACHE`)에 풉니다. github.com 접속과 약 15MB가 필요하며 관리자 권한은 요청하지 않습니다. `--no-inno-download`, `build_all(..., inno_download=False)`, `PYI_DOCTOR_NO_INNO_DOWNLOAD=1`로 끌 수 있습니다. Inno Setup은 자체 라이선스를 따르는 제3자 소프트웨어이므로, 사용 전에 약관(다운로드 페이지의 [상업적 사용 안내](https://jrsoftware.org/isdl.php) 포함)을 확인하세요. GitHub 업로드는 [GitHub CLI](https://cli.github.com/)가 필요합니다.

</details>

## 설정 없이 시작하기

첫 빌드에는 설정이 필요하지 않습니다. `[tool.pyi-doctor]` 표가 없으면 프로젝트 폴더를 보고 설정을 추정하고, 추정한 값을 출력합니다.

<table>
<tr>
<th width="300" align="left">설정</th>
<th width="700" align="left">추정 근거</th>
</tr>
<tr><td><code>entry</code></td><td><code>main.py</code>, <code>app.py</code>, <code>__main__.py</code> 등, 또는 <code>if __name__ == "__main__"</code>이 있는 스크립트</td></tr>
<tr><td><code>name</code></td><td><code>[project].name</code>, 스크립트 이름 또는 폴더 이름</td></tr>
<tr><td><code>version</code></td><td><code>[project].version</code> 또는 스크립트의 <code>__version__</code></td></tr>
<tr><td><code>console</code></td><td>스크립트(또는 그 스크립트가 불러오는 옆 파일)가 tkinter·customtkinter·PySide/PyQt·wx·pygame·kivy·flet 등을 import하면 <code>false</code></td></tr>
<tr><td><code>icon</code>, <code>license_file</code>, <code>add_data</code></td><td>폴더나 <code>assets/</code>의 <code>.ico</code>, <code>LICENSE</code>, <code>assets/</code>·<code>data/</code>·<code>resources/</code> 같은 폴더</td></tr>
</table>

```bash
pyi-doctor check                 # 빌드 전 빠른 점검(수 초)과 고칠 방법
pyi-doctor build                 # 또는 pyi-doctor build main.py / 프로젝트 폴더 경로
pyi-doctor init --write          # 추정값 + 새 고정 app_id를 pyproject.toml에 저장
```

`check`는 PyInstaller, 가상환경, Inno Setup, 진입 스크립트 문법, 아이콘(올바른 `.ico`, 256x256 포함 여부), `app_id`, 배포자, 누락 파일, 크로스 빌드 제한을 봅니다. `build`도 먼저 같은 점검을 하고 PyInstaller가 실패할 문제가 있으면 멈춥니다(`--no-check`로 건너뜀). 끝나면 단계표, 결과 파일, **Next steps**(예: "hidden_imports에 'x' 추가", Inno Setup 받는 곳)를 출력합니다. 추정은 휴리스틱이므로 배포 전에 확인하세요.

설정 이름 오타에는 제안이 붙습니다: `unknown setting 'hiden_imports' (did you mean 'hidden_imports'?)`.

## 자세한 사용법

<details>
<summary><b>AI 코딩 에이전트용</b></summary>
<br>

`--brief`를 주면 조치가 필요한 내용만 한 줄씩 출력하고, `--json`도 압축됩니다(`diagnose`는 점수·등급·요인 키만, `check`는 문제·경고만). AI 코딩 에이전트 환경(`AI_AGENT`, `CLAUDECODE`, `CURSOR_AGENT`, `CODEX_SANDBOX`, `GEMINI_CLI`, `AIDER_MODEL`)이 감지되면 자동으로 켜지고, `PYI_DOCTOR_BRIEF=1` / `0` 또는 `--brief` / `--no-brief`로 바꿀 수 있습니다.

```
$ pyi-doctor build
guessed: entry=main.py name=demo console=true
FAILED: 8 steps, 1 need attention
FAIL smoke: onedir: failed (exited with code 1 (expected 0))
release: /work/demo/dist/release (4 files)
next: add 'requests' to hidden_imports (or check that the package is installed in the build environment)
```

위 예시에서 빌드 출력이 2,155자에서 703자로 줄었습니다.

`build --json`은 결과를 JSON 하나로 출력합니다. 다음 할 일은 고정된 `kind`, 바꿀 설정 `key`, 넣을 `value`를 가진 action으로 나오므로 에이전트가 문장을 해석할 필요가 없습니다.

```json
{"ok":false,"steps":[{"name":"smoke","status":"failed","message":"onedir: failed (exited with code 1 (expected 0))"}],
 "actions":[{"kind":"add_hidden_import","text":"add 'pefile' to hidden_imports ...","key":"hidden_imports","value":"pefile","auto":true}],
 "release":"/work/demo/dist/release","report":"/work/demo/dist/release/report.json"}
```

`auto: true`는 `build --fix`가 스스로 적용하는 변경입니다. 빌드 환경에 설치되지 않은 모듈은 pip 이름과 함께 `install_package`로 나옵니다(예: `cv2` -> `opencv-python`). `pyi-doctor explain KEY`는 요인·action·점검 키의 뜻을, `pyi-doctor explain exit-codes`는 종료 코드(0 성공, 1 실패, 2 잘못된 인자)를 출력합니다. `--json`일 때 오류는 `{"ok": false, "error": "..."}`로 나옵니다.

### MCP 서버

`pyi-doctor mcp`는 표준 입출력으로 [Model Context Protocol](https://modelcontextprotocol.io) 서버를 띄웁니다(추가 의존성 없음). 도구: `check`, `build`(`fix`, `write`, `target`, `onefile`), `diagnose`, `inspect`, `compare`, `smoke`, `scan`(VirusTotal, `upload` 없이는 해시만), `explain`. `--brief --json`과 같은 압축 JSON을 돌려줍니다.

```json
{"mcpServers": {"pyi-doctor": {"command": "pyi-doctor", "args": ["mcp"]}}}
```

Claude Code: `claude mcp add pyi-doctor -- pyi-doctor mcp`. 상대 경로는 서버의 작업 폴더 기준이고 빌드 로그는 stderr로 나갑니다. `pyi-doctor quickref`는 짧은 사용법 요약을 출력하므로 에이전트가 이 README를 읽지 않아도 됩니다. 같은 내용이 [llms.txt](llms.txt)에 있습니다.

`examples/hello` 기준 측정값입니다(리눅스 x86_64, Python 3.13, PyInstaller 6.22.3, onedir + onefile. 명령 실행 시간만이며 에이전트 자체의 생각 시간은 빠져 있고, 토큰은 약 4글자당 1토큰으로 추정).

<table>
<tr>
<th width="250" align="left">에이전트 작업 흐름</th>
<th width="500" align="left">시간</th>
<th width="250" align="left">에이전트가 읽는 글</th>
</tr>
<tr><td><code>quickref</code> + <code>check</code> + <code>build</code> (짧은 출력)</td><td>13.6초</td><td>1,854자 (약 460토큰)</td></tr>
<tr><td>README + <code>check</code> + <code>build</code> (전체 출력)</td><td>같음</td><td>29,271자 (약 7,300토큰)</td></tr>
</table>

설정 없는 단일 스크립트의 첫 빌드(`pyi-doctor build`, onedir만)는 5.9초였습니다. 고치고 다시 빌드할 때마다 빌드 한 번이 더해집니다. 시간은 컴퓨터와 앱 크기에 따라 다릅니다.

</details>

<details>
<summary><b>VirusTotal과 오탐 신고</b></summary>
<br>

```bash
export VT_API_KEY=...                       # VirusTotal 계정의 무료 API 키
pyi-doctor scan dist/release/MyApp-1.0.0-setup.exe
pyi-doctor scan MyApp.exe --upload          # 해시를 모르면 파일 업로드
pyi-doctor build --virustotal lookup        # 빌드 단계로도 실행; 탐지 결과는 av-submission-notes.txt에 추가
```

`--upload` 없이는 SHA-256 해시만 보냅니다. 방금 빌드한 파일은 보통 VirusTotal에 없으므로 처음 확인할 때는 `--upload`가 필요합니다. **업로드한 파일은 VirusTotal이 협력사와 공유합니다.** 비공개로 두려는 소프트웨어는 올리지 마세요. 공개 API는 분당 4회로 제한됩니다. 결과는 제3자 엔진의 판정이며 시간이 지나면 바뀔 수 있고, 탐지가 없다고 안전하거나 앞으로 탐지되지 않는다는 뜻은 아닙니다. 엔진별 오탐 신고처는 VirusTotal의 연락처 목록에서 가져왔으며, 실제 신고는 사용자가 합니다. `--fail-on-detection`을 주면 탐지가 있을 때 종료 코드 1(CI용).

</details>

<details>
<summary><b>서명 (실험 기능)</b></summary>
<br>

```bash
export PYI_DOCTOR_SIGN_PASSWORD=...                     # .pfx 비밀번호 (명령줄 옵션으로는 받지 않음)
pyi-doctor build --sign --sign-pfx cert.pfx             # Windows: signtool, 리눅스·맥: osslsigncode
pyi-doctor build --sign --sign-thumbprint 1A2B...       # Windows 인증서 저장소
pyi-doctor build --sign --sign-dlib Azure.CodeSigning.Dlib.dll --sign-metadata metadata.json  # Azure Artifact Signing
pyi-doctor sign MyApp.exe --sign-pfx cert.pfx           # 이미 있는 파일에 서명
```

같은 설정을 `PYI_DOCTOR_SIGN_PFX`, `PYI_DOCTOR_SIGN_THUMBPRINT`, `PYI_DOCTOR_SIGN_DLIB`, `PYI_DOCTOR_SIGN_METADATA`, `PYI_DOCTOR_SIGN_TIMESTAMP`(기본 `http://timestamp.digicert.com`, `none`이면 타임스탬프 없음)로 줄 수 있습니다. pyi-doctor는 서명 도구를 실행할 뿐 인증서를 제공하지 않으며, 서명이 백신의 허용을 보장하지 않습니다. signtool에 .pfx를 쓸 때 비밀번호는 `/p`로 전달되어 signtool이 도는 동안 같은 PC의 다른 프로세스가 볼 수 있습니다. pyi-doctor 자체 출력에서는 지웁니다.

</details>

<details>
<summary><b>빌드 내용 확인·비교</b></summary>
<br>

```bash
pyi-doctor inspect dist/portable/MyApp        # onedir 폴더나 exe, onefile exe도 가능
pyi-doctor compare old/MyApp.exe new/MyApp.exe
```

`inspect`는 exe 뒤에 붙은 CArchive와 PYZ의 모듈 목록을 표준 라이브러리만으로 읽습니다. 아무것도 실행하거나 import하지 않으므로 리눅스·맥에서 윈도우 exe도 확인할 수 있습니다. onefile 빌드의 크기는 압축 전 크기입니다. 실수로 들어가는 경우가 많은 큰 패키지(Qt, NumPy, pandas, Tcl/Tk 등)를 따로 보여 주므로, 앱이 쓰지 않으면 `excludes`에 넣을 수 있습니다. `compare`는 크기·위험 점수 변화와 추가·제거된 모듈·바이너리·위험 요인을 보여 주어, 의존성 업데이트로 새로 들어온 것을 릴리스 전에 찾는 데 쓸 수 있습니다.

```python
from pyi_doctor import inspect_bundle, compare_builds, build_with_fixes

b = inspect_bundle("dist/onefile/MyApp.exe")
diff = compare_builds("v1/MyApp.exe", "v2/MyApp.exe")
report, fixes = build_with_fixes(project, rounds=4)
```

</details>

<details>
<summary><b>다른 파이썬 버전으로 빌드</b></summary>
<br>

PyInstaller는 빌드하는 파이썬을 exe에 넣고, 그 파이썬이 앱의 바이트코드를 만들기 때문에 exe의 파이썬 버전은 항상 빌드한 파이썬과 같습니다. `--python`을 주면 pyi-doctor를 실행하는 파이썬은 그대로 두고 그 버전으로 빌드합니다.

```bash
pyi-doctor build --python 3.14          # 3.14 최신 패치
pyi-doctor build --python 3.12.10       # 정확한 릴리스
pyi-doctor build --python 3.16.0a2      # 프리릴리스 (배포용 비권장)
pyi-doctor build --python 3.11 --target win   # 파이썬 3.11로 크로스 빌드
```

1. 설치된 파이썬이 있으면 씁니다(윈도우 `py` 런처, `PATH`의 `pythonX.Y`). 없으면 [uv](https://docs.astral.sh/uv/)가 내려받습니다(GitHub의 python-build-standalone 빌드). uv가 없으면 pyi-doctor가 먼저 PyPI에서 캐시에 설치합니다.
2. 캐시(`~/.cache/pyi-doctor/envs/<버전>`, 또는 `PYI_DOCTOR_CACHE`)에 빌드 환경을 만들고 PyInstaller와 앱 패키지를 설치합니다. 앱 패키지는 진입 스크립트가 import하는 외부 모듈(`try` 안 포함), 설정의 `requirements`, 프로젝트 폴더의 `requirements.txt`, `-r FILE`입니다. 그 파이썬용 wheel이 없는 패키지는 경고와 함께 건너뜁니다. 환경은 다음 빌드에 재사용합니다.
3. 그 환경에서 같은 `pyi-doctor build` 명령을 실행합니다.

라이브러리: `pyi_doctor.pyswitch.run_build("3.14", ["--onefile"], project)`, `pyi_doctor.pyswitch.ensure_python("3.14")`. MCP: `build` 도구의 `python`. 처음에는 PyPI·GitHub 접속이 필요합니다. 앱의 다른 모듈에서만 import하는 패키지나 pip 이름과 import 이름이 다른 패키지는 찾지 못할 수 있으니 `requirements`에 적어 주세요.

확인: 리눅스의 파이썬 3.13에서 실행한 pyi-doctor로 3.9(크로스 빌드)·3.11·3.15·3.16.0a2 exe를 만들었고, Wine 11의 윈도우 파이썬 3.15.2에서 requests·PyYAML을 쓰는 앱을 3.12.16으로 설치 프로그램까지 빌드했습니다.

</details>

<details>
<summary><b>리눅스·맥에서 윈도우 exe 빌드 (실험 기능)</b></summary>
<br>

PyInstaller는 크로스 컴파일을 하지 않아 윈도우 exe를 만들려면 보통 윈도우(또는 Wine)가 필요합니다. `pyi-doctor build --target win`은 Wine 없이 리눅스·맥에서 PyInstaller 형식의 윈도우 exe를 만듭니다.

```bash
pyi-doctor build --target win -r requirements.txt
```

```python
from pyi_doctor import Project, build_windows

project = Project(entry="main.py", name="MyApp", version="1.0.0", requirements=["requests"])
onedir = build_windows(project)                  # dist/portable/MyApp/MyApp.exe (+ _internal)
single = build_windows(project, onefile=True)    # dist/onefile/MyApp.exe
```

결과물은 onedir 폴더, 단일 exe(선택), 윈도우에서 컴파일하는 상대 경로 Inno Setup 스크립트(`dist/MyApp.iss`)입니다. 참고로 [pynsist](https://pynsist.readthedocs.io/en/latest/faq.html)도 리눅스·맥에서 빌드되지만 결과물은 설치 프로그램뿐입니다.

동작 방식: python.org 윈도우 임베디드 배포판(빌드 PC와 같은 파이썬 minor 버전), 설치된 PyInstaller와 같은 버전의 `win_amd64` wheel(윈도우 부트로더), 의존성의 `win_amd64`·순수 파이썬 wheel을 받아(`~/.cache/pyi-doctor`에 캐시) PyInstaller의 modulegraph로 모듈을, pefile로 `.pyd`가 쓰는 DLL을 찾습니다. PyInstaller hook은 패키지를 import하지 않고 풀어둔 파일을 읽는 방식으로 실행합니다. 그다음 PYZ·`base_library.zip`·CArchive를 PyInstaller 형식으로 쓰고, 아이콘·버전 정보·매니페스트를 순수 파이썬으로 PE 리소스에 넣습니다. exe를 실행해 보지는 않으므로 [예제 워크플로](examples/github-actions/cross-build-windows.yml)처럼 `windows-latest`에서 실행 테스트를 한 뒤 배포하는 것을 권장합니다.

아래 경우에는 파일을 쓰기 전에 이유 목록과 함께 중단합니다: 64비트 윈도우(x64) 외 대상(32비트·ARM64), 해당 파이썬 버전용 `win_amd64`·순수 파이썬 wheel이 PyPI에 없는 패키지, 패키지 import가 필요하거나 `hook(hook_api)`를 쓰는 등 파일로 대체할 수 없는 hook, tkinter(customtkinter 포함; 임베디드 배포판에 Tcl/Tk 없음), wheel에도 없고 알려진 윈도우 시스템 DLL도 아닌 DLL.

크로스 빌드 종단 테스트(json·sqlite3·ssl·colorama, Wine 11에서 exe 실행)는 리눅스의 Python 3.9.25, 3.10.22, 3.11.18, 3.12.16, 3.13.18, 3.14.10, 3.15.2, 3.16.0a2에서 통과합니다. 임베디드 배포판은 같은 minor 버전 중 윈도우 파일이 있는 가장 최신 패치를 씁니다(보안 패치 전용 릴리스는 소스만 있어 3.9~3.12는 3.9.13·3.10.11·3.11.9·3.12.10). 프리릴리스 파이썬은 같은 프리릴리스의 임베디드 배포판을 씁니다. 이전에 리눅스, 파이썬 3.13에서 표준 라이브러리(ssl·sqlite3·ctypes), requests, PyYAML, click, rich, tqdm, colorama, charset-normalizer, Pillow, pydantic 2, psutil, orjson, pywin32를 빌드해 Wine 9에서 onedir·onefile로 실행을 확인했습니다. numpy는 빌드는 되었으나 Wine 9에서는 실행할 수 없었습니다. 그 밖의 패키지는 확인하지 않았고, 실제 윈도우에서의 결과는 다를 수 있습니다.

</details>

<details>
<summary><b>설정</b></summary>
<br>

`pyproject.toml`에 아래 표를 추가합니다(`pyi-doctor init --write`로 템플릿 추가 가능).

```toml
[tool.pyi-doctor]
entry = "main.py"
name = "MyApp"
version = "1.0.0"
publisher = "Your Name"
icon = "assets/app.ico"
app_id = "고정-GUID"          # 첫 배포 후에는 바꾸지 말 것
console = false
onefile = false
license_file = "LICENSE"
add_data = ["assets=assets"]
languages = ["english", "korean"]
```

`app_id`를 비워 두면 publisher와 name으로 GUID를 만듭니다. 둘 중 하나를 바꾸면 GUID도 바뀌어 기존 설치본을 업그레이드로 인식하지 못하므로, 첫 배포 전에 고정값을 넣는 것을 권장합니다. 이미 다른 Inno Setup 스크립트로 배포한 앱이면 그 AppId를 그대로 넣으면 됩니다(GUID가 아닌 문자열도 가능). 설치 화면·시작 메뉴에 보일 이름은 `display_name`, 설치 파일 이름은 `installer_name`(예: `"{name}_Setup_v{version}"`)으로 따로 정할 수 있습니다. 전체 설정 목록은 [README.md](README.md#configuration)에 있습니다.

</details>

<details>
<summary><b>창 자세히 보기</b></summary>
<br>

```bash
pip install pyi-doctor
pyi-doctor            # 인자 없이 실행하면 창이 열립니다 (pyi-doctor gui, pyi-doctor-gui도 같음)
pyi-doctor shortcut   # 선택: 바탕화면에 바로가기를 만들고, 다음부터는 더블클릭으로 엽니다
```

인자 없이 실행하면 화면이 있을 때 창이 열리고, AI 에이전트 환경이나 화면이 없는 곳에서는 평소처럼 도움말을 출력합니다. `shortcut`은 Windows 바탕화면에 `pyi-doctor.lnk`(콘솔 창 없음), 리눅스는 앱 메뉴 항목, macOS는 바탕화면에 `pyi-doctor.command`를 현재 사용자용으로만 만듭니다. 창 안의 *바탕화면 바로가기 만들기* 버튼도 같습니다.

tkinter로 만든 창이며 탭이 세 개입니다.

**쉬운 빌드** (처음 열리는 탭, 시스템 언어에 따라 한국어·영어, 오른쪽 위 버튼으로 전환): `.py` 파일이나 폴더를 고르고, 설정(프로그램 이름, 아이콘, 버전, 만든 사람/회사, 창/콘솔 방식)을 확인한 뒤 *프로그램 만들기*를 누릅니다. *아이콘 선택...*은 `.ico`, `.png`, `.jpg`를 받아 프로젝트 폴더에 `.ico`를 만듭니다(256x256 이하 정사각형 PNG는 추가 패키지 없이, 그 외 그림은 Pillow가 필요하며 창에서 설치할 수 있음). *설정 저장*은 설정을 고정 `app_id`와 함께 `pyproject.toml`에 저장해, 다음 버전이 설치된 버전을 업그레이드하게 합니다. 먼저 빠른 점검을 하고, 실행 테스트에서 빠진 모듈·데이터 파일이 나오면 채워 넣고 다시 빌드합니다(최대 3번). 컴퓨터에 패키지가 없으면 버튼 하나로 pyi-doctor를 실행 중인 파이썬에 pip로 설치하고 다시 빌드합니다. 결과는 나눠 줄 파일(설치 파일, 포터블 zip, exe 하나), 시작 테스트 결과(통과는 앱이 켜졌다는 뜻이며 끈 것은 pyi-doctor), 백신 오탐 위험 정도, 다음에 할 일로 쉬운 말로 보여 줍니다. 패키지 설치 여부는 PyInstaller가 쓰는 것과 같이 새로 띄운 파이썬으로 확인하므로, 창을 연 채로 설치한 패키지도 찾습니다. 설치 뒤 OpenCV 패키지가 둘 이상(예: mediapipe가 opencv-contrib-python을 함께 설치)이면 하나만 남깁니다.

**고급** 탭에서는 모든 설정을 다룹니다. *Open project folder...*(또는 `pyi-doctor gui 프로젝트경로`)로 폼을 채우고, 빠진 설정은 추정합니다. 진입 스크립트를 고르면 비어 있는 칸(이름·버전·아이콘·콘솔 여부)이 채워집니다. 단계를 체크해 *Build*를 누르면 단계별 로그와 다음 할 일 요약이 표시됩니다. *Check*는 빠른 점검, *Save settings*는 새 고정 `app_id`를 포함한 `[tool.pyi-doctor]` 저장, *Open output folder* / *Open report*는 결과 열기이며, 마지막 입력값은 다음 실행 때 복원됩니다. **Diagnose** 탭에서는 `.exe`를 골라 위험 요인을 확인합니다. 모든 탭이 명령줄과 같은 `build_all()` / `diagnose()`를 실행합니다. python.org의 Windows·macOS 설치본에는 tkinter가 포함되어 있고, Debian/Ubuntu에서는 `python3-tk` 설치가 필요합니다. 쉬운 말 설명은 간추린 것이며, *자세히 보기*로 전체 로그를 볼 수 있습니다.

</details>

<details>
<summary><b>명령줄</b></summary>
<br>

```bash
pyi-doctor build                        # 전체 실행 (pyproject.toml 또는 추정 설정)
pyi-doctor build main.py --icon app.ico --publisher "Me" --open
pyi-doctor check                        # 빌드 전 빠른 점검
pyi-doctor quickref                     # 짧은 사용법 요약 (AI 에이전트용)
pyi-doctor build --onefile --no-defender
pyi-doctor build --target win -r requirements.txt   # 리눅스·맥에서 윈도우 exe (실험 기능)
pyi-doctor build --fix --write          # 빠진 hidden import·데이터 파일 채워 다시 빌드 후 저장
pyi-doctor build --json                 # 결과 + 구조화된 action을 JSON으로
pyi-doctor diagnose MyApp.exe           # 아무 exe나 점수화
pyi-doctor inspect dist/portable/MyApp  # 포함된 모듈·바이너리·크기
pyi-doctor compare old.exe new.exe      # 두 빌드 비교
pyi-doctor scan MyApp.exe [--upload]    # VirusTotal 결과 (VT_API_KEY)
pyi-doctor sign MyApp.exe --sign-pfx cert.pfx   # Authenticode 서명 (실험 기능)
pyi-doctor build --sign --virustotal lookup     # 서명·VirusTotal을 빌드 단계로
pyi-doctor explain stock_bootloader     # 요인·action·점검 키 설명
pyi-doctor mcp                          # AI 에이전트용 MCP 서버
pyi-doctor diagnose MyApp.exe --no-icon # 기본 아이콘 항목까지 포함
pyi-doctor smoke MyApp.exe -- --version
pyi-doctor iss                          # Inno Setup 스크립트만 생성
pyi-doctor init --write                 # 추정값 + 새 app_id로 [tool.pyi-doctor] 추가
pyi-doctor gui                          # 데스크톱 창 열기 (그냥 pyi-doctor도 같음)
pyi-doctor shortcut                     # 창을 여는 바탕화면 바로가기
pyi-doctor icon logo.png                # logo.ico 만들기 (PNG는 추가 패키지 없이, JPG 등은 Pillow 필요)
```

</details>

<details>
<summary><b>백신 점수에 대해</b></summary>
<br>

점수는 PyInstaller 실행 파일의 휴리스틱 탐지에 영향을 준다고 흔히 알려진 요인에 고정 가중치(UPX 30, onefile 20, 버전 정보 없음 15, 서명 없음 15, 기본 부트로더 10, 쓰기+실행 섹션 10, 악성 도구에도 흔한 모듈 10, 기본 아이콘 5)를 더한 값입니다. 모듈 요인은 `pynput`, `keyboard`, `browser_cookie3`, `win32crypt`, `mss` 같은 모듈을 보며, 정상 앱도 쓰는 모듈이고 검사기가 고려할 수 있다는 뜻일 뿐입니다. 자신의 빌드끼리 비교하는 용도이며, Microsoft Defender나 다른 제품의 판정을 예측하지 않습니다. 점수가 낮아도 탐지될 수 있습니다.

pyi-doctor는 코드를 난독화·암호화하거나 검사를 피하도록 숨기지 않습니다. 버전 정보, 패커 미사용, onedir 구성, 서명 안내 같은 일반적인 배포 관행을 적용하고 오탐 신고 준비를 돕습니다. 신뢰할 수 있는 인증 기관의 코드 서명이 일반적으로 가장 효과적인 방법입니다. `--sign`은 사용자의 인증서로 서명 도구를 실행할 뿐이며, 인증서 발급은 이 도구의 범위 밖입니다.

</details>

<details>
<summary><b>측정값 (동봉 예제)</b></summary>
<br>

`examples/hello`, Linux x86_64, Python 3.13, PyInstaller 6.22.3 기준(설치 프로그램 단계는 Windows 전용이라 제외): onedir 4.5초, onefile 12.2초, 라이선스·SBOM 0.8초, 스모크 테스트 0.6초, 진단 0.1초 미만, 릴리스 정리 1.5초, **합계 19.7초**.

테스트: 350개(실제 PyInstaller 빌드 3개, 크로스 빌드 2개, Windows의 Inno Setup 다운로드 1개 포함), 리눅스의 Python 3.9~3.15와 3.16.0a2에서 통과합니다. 윈도우 전체 과정(onedir·onefile·실행 테스트·Inno Setup 다운로드와 설치 프로그램·설치된 앱 실행)도 Wine 11에서 Windows Python 3.15.2와 3.16.0a2로 확인했습니다. CI는 Linux·Windows에서 Python 3.9~3.15로 유닛 테스트를, Linux에서 버전별 크로스 빌드와 Windows 실행 테스트를 합니다. Windows 전용 경로(버전 정보, Inno Setup 컴파일, Defender 검사, 스모크 테스트의 오류 창 감지)는 Windows CI 작업에서 실행됩니다.

</details>

## 알려진 한계

- 설치 프로그램·버전 정보·Defender 검사는 Windows에서만 동작합니다. 다른 OS에서는 `.iss` 스크립트만 생성합니다.
- 스모크 테스트는 휴리스틱입니다. 파이썬 환경은 빼지만 깨끗한 PC(설치된 DLL, Visual C++ 런타임, 글꼴 등)를 재현하지는 않습니다. 계속 실행 중인 GUI 앱은 "시작됨"으로 봅니다. 창 상태를 직접 정하는 앱은 테스트 중에 보일 수 있습니다. 창 모드 앱이 오류로 멈추면 PyInstaller 오류 창이 뜨는데, Windows에서 창 제목으로 이를 찾으며 모든 경우를 잡지 못할 수 있습니다.
- 부트로더 확인은 exe의 코드 섹션(`.text`)을 이 PC에 있는 PyInstaller 기본 윈도우 부트로더(설치된 PyInstaller(윈도우), `--target win`이 캐시한 `win_amd64` wheel)와 비교합니다. 이 PC에 없는 PyInstaller 버전으로 만든 exe는 `unknown`으로 표시되고 점수에 넣지 않습니다.
- 라이선스 고지는 패키지 메타데이터에서 만들며 메타데이터가 없거나 틀릴 수 있고, 동적으로 불러오는 패키지는 빠질 수 있습니다. 생성된 파일을 검토해야 합니다.
- `--fix`는 실행 테스트의 오류 메시지를 보고 `hidden_imports`(빌드 환경에 설치된 모듈)와 `add_data`(프로젝트 폴더에 있는 파일)만 추가하며 코드는 고치지 않습니다. 작업 폴더 기준으로 여는 파일은 알려 주기만 합니다. 추가된 설정을 검토해야 합니다.
- `inspect`는 PyInstaller 4.x~6.x 아카이브를 읽으며 다른 형식은 읽을 수 없다고 표시합니다. 악성 도구에도 흔한 모듈 목록은 짧은 고정 목록이며, 목록에 없다고 검사기 판정이 달라진다는 뜻은 아닙니다.
- PyInstaller만 지원합니다(Nuitka·cx_Freeze 미지원). 자동 업데이트 기능은 없습니다.
- 서명은 실험 기능입니다. osslsigncode와 자체 서명 인증서로 확인했고, signtool·Azure Artifact Signing은 Microsoft 문서대로 인자를 넘기며 인증서 환경에 따라 결과가 다릅니다.
- VirusTotal 조회는 제3자 서비스와 그 API 제한·약관에 따르며, 결과는 빌드 후에도 바뀔 수 있습니다.
- 윈도우 크로스 빌드(`--target win`)는 실험 기능입니다. 위 범위만 다루고, 모든 PyInstaller hook을 확인한 것이 아니며, exe를 실행해 보지 않습니다. python.org·PyPI 다운로드는 HTTPS 외 서명 검증을 하지 않습니다.

## 고지

pyi-doctor는 규칙 기반이라 문제를 놓치거나 없는 문제를 보고할 수 있습니다. 리포트는 참고용이며 직접 하는 테스트, 라이선스 검토, 관련 법령상 의무를 대신하지 않습니다. 결과 확인과 라이선스·법령 준수 책임은 사용자에게 있습니다. 이 소프트웨어는 MIT License에 따라 어떠한 보증도 없이 "있는 그대로(AS IS)" 제공됩니다.

pyi-doctor는 독립 프로젝트이며 PyInstaller 프로젝트, Jordan Russell / Inno Setup, Microsoft, GitHub, VirusTotal, 각 백신 회사와 관련이 없고 이들의 보증을 받지 않았습니다. 각 제품명은 해당 소유자의 상표입니다.

## 라이선스

MIT © 2026 [서주원](https://github.com/sjw0328) (Juwon Seo, OMEGA SYSTEMS) · 문의: seodes105@gmail.com

---

<sub>다운로드는 2026년 12월 26일 기준 pepy.tech 누적값이며 봇과 CI 트래픽을 포함합니다.</sub>
