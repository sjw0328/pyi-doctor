# Changelog

## 2.3.3 - 2027-01-01

Documentation, no change to how builds work

- README: getting started with the window (GUI), and a table of what is available on Windows, macOS and Linux.
- New screenshots of the Easy tab.
- PyPI: updated summary, keywords and supported systems.

## 2.3.2 - 2026-12-13

Listing fix, no change to how builds work

- MCP Registry: `server.json` description shortened to the registry's 100-character limit, so the listing publishes.

## 2.3.1 - 2026-12-13

Docs and listings, no change to how builds work

- API reference published at https://sjw0328.github.io/pyi-doctor/ (rebuilt on each push to main).
- The MCP server is listed in the official MCP Registry as `io.github.sjw0328/pyi-doctor` (`uvx pyi-doctor mcp`).
- PyPI: more keywords; the Documentation link points to the API reference.

## 2.3.0 - 2026-12-07

Python 3.16 and later: build with 3.14

- On a Python newer than every PyInstaller release (3.16 and later, prereleases included), `build` now builds with Python 3.14: it is found on the computer or downloaded with uv, a build environment with PyInstaller and the app's packages is made in the cache, and the exe contains Python 3.14. Most packages ship wheels for 3.14, which 3.16 prereleases often lack. Applies to the CLI, the window (both tabs), the MCP server and `build_all()`, native and cross builds.
- Keep the running Python: `build --no-python-switch`, `build_all(..., switch_python=False)` or `PYI_DOCTOR_NO_PYTHON_SWITCH=1`. Another version: `build --python 3.13` or `PYI_DOCTOR_FALLBACK_PYTHON=3.13`.
- The newest supported version is read from the installed PyInstaller's `Requires-Python`; when a PyInstaller release supports 3.16, 3.16 builds with itself again.
- Library: `pyi_doctor.pyswitch.auto_version()`, `build_all_with()`, `Report.from_dict()`.
- Checked with Python 3.16.0a2 on Linux: CLI build (the app's `requests` installed into the 3.14 environment, exe ran on 3.14), `build_all()` (window path), `--no-python-switch`, and the Windows cross build (exe with `python314.dll`).

## 2.2.3 - 2026-12-07

Python 3.16

- Fixed: `pip install pyi-doctor` failed on Python 3.16 (prereleases). Every PyInstaller release declares `Requires-Python <3.16`, so pip could not resolve the PyInstaller dependency. On 3.16+ PyInstaller is no longer a package dependency; `build` (and the cross build) installs it on first use with `pip install --ignore-requires-python`. Library: `pyi_doctor._env.ensure_pyinstaller()`.
- The cross build downloads the PyInstaller Windows wheel with `--ignore-requires-python` (it failed on 3.16 for the same reason).
- When this Python has no pip (virtual environments made by uv), pip is added with `ensurepip` instead of stopping. Library: `pyi_doctor._env.ensure_pip()`.
- `check`: a missing PyInstaller is a warning (the build installs it), no longer a failure.
- Checked with Python 3.16.0a2 on Linux: install with pip, full test suite, native build and cross build.

## 2.2.2 - 2026-12-06

Start test that looked like a crash

- The start test opens the built app and, when it is still running after `smoke_timeout` seconds, closes it on purpose. Seen during a build, that looked like an exe that crashes. On Windows the app now starts minimized without taking the focus (`STARTUPINFO` `SW_SHOWMINNOACTIVE`); `pyi-doctor smoke --show` starts it normally. Library: `smoke.run(..., minimized=True)`.
- The step message says what happened: `passed-alive (ran 15s, then closed by pyi-doctor on purpose)`, `passed-exit (the app ended by itself, code 0)`, `failed (exited with code 1 (expected 0))`. `pyi-doctor smoke` prints the same note.
- Easy tab: the result shows a "Start test" section per exe (passed and why the app closed, or failed and why) with a note that the closing is done by pyi-doctor. The status line during the test says the same. Library: `pyi_doctor.easy.smoke_lines()`.

Packages installed while the window is open

- Fixed: after the install button (or `pip install` in another window) the Easy tab kept saying the package was missing. When the Python is installed for all users, pip installs into the per-user folder (`%APPDATA%\Python\PythonXY\site-packages`); if that folder did not exist when pyi-doctor started, the running window never looked there, while PyInstaller (a new process) did. Package checks (`imports`, `optional_imports`, the `install_package` / `add_hidden_import` choice after a start test) now ask a newly started `sys.executable`, as PyInstaller sees it, and the running process adds the per-user folder when it appears. The same applied to PyInstaller installed with the button. Library: `pyi_doctor._env`.
- After the install button, the packages are looked up again; when pip finished but the Python still cannot import one, the install is reported as failed with the Python's path. When pip fails, the lines that say why are shown (no build for this Python version: with a hint to `build --python 3.12`), in the result area instead of one cut line.
- The `optional_imports` text no longer says the exe runs "without error": code that uses a missing package may fail in the exe.
- pip runs without a console window from the window app.

OpenCV installed more than once

- `opencv-python`, `opencv-contrib-python` and their `-headless` variants all install the same `cv2` folder. mediapipe 1.x pulls `opencv-contrib-python`, so installing it next to `opencv-python` leaves two packages overwriting each other's files, which can break `cv2` in the exe. New check `opencv` (warning) when the app imports `cv2` or a package that loads it (mediapipe, ultralytics, ...). After the Easy tab installs packages, only one OpenCV package is kept (contrib if any, with GUI support if any had it), same version. Library: `pyi_doctor._env.opencv_conflict()`, `fix_opencv()`.

Tested: full test suite (339 tests) on Linux with Python 3.13. The minimized start was not run on Windows for this release.

## 2.2.1 - 2026-12-06

Build with another Python version

- New `build --python X.Y[.Z]` (for example `3.14`, `3.12.10`, `3.16.0a2`): the exe gets that Python version, whatever Python runs pyi-doctor. An installed interpreter is used when found (`py` launcher, `pythonX.Y`); otherwise uv downloads it, and uv is installed from PyPI into the cache when missing. A build environment in the cache (`envs/<version>`) gets PyInstaller and the app's packages (entry-script imports, `requirements`, `requirements.txt`, `-r`), then the same build command runs there. Works with `--target win`. Library: `pyi_doctor.pyswitch`; MCP: `build` takes `python`.
- Tested: from Python 3.13 on Linux, exes built with 3.9 (cross), 3.11, 3.15 and 3.16.0a2; from Windows Python 3.15.2 under Wine 11, a 3.12.16 exe with requests and PyYAML including the installer.

Tested: full test suite (327 tests) on Linux with Python 3.9 to 3.15 and 3.16.0a2.

## 2.2.0 - 2026-12-05

Python versions up to 3.15 and 3.16 prereleases

- Python 3.15 is supported (classifier, CI). The PyInstaller dependency now has a minimum per Python version: 6.10 for 3.13, 6.15 for 3.14, 6.21 for 3.15 (the first releases whose `Requires-Python` includes them).
- `pyi-doctor check` compares the installed PyInstaller with the running Python. Too old for this Python: `failed` with the upgrade command. Python newer than every PyInstaller release (3.16 prereleases): `warning`; builds may work but are untested upstream. Library: `pyi_doctor.preflight.pyinstaller_support()`.
- Python 3.16 prereleases (tested with 3.16.0a2): native builds and the cross build work. pip refuses PyInstaller on 3.16 until PyInstaller supports it; install it with `pip install --ignore-requires-python pyinstaller`.

Cross build (`--target win`)

- Fixed: on Python 3.9, 3.10 and 3.11 the cross build stopped with "no Windows embeddable package found". Security-only releases ship no Windows files, and the last release with them was more than 8 releases back. The last binary releases of the security-only branches (3.9.13, 3.10.11, 3.11.9, 3.12.10) are now pinned, and other branches try every listed release instead of the newest 8.
- The newest patch release with an embeddable package is used even when an older one is cached (for example 3.14.10 instead of a cached 3.14.6). Without network access the newest cached one is used.
- Python 3.16 renamed the package to `python-X.Y.Z-embeddable-amd64.zip`; both names are tried. A prerelease Python (`3.16.0a2`) uses the package of the same prerelease, because bytecode can change between prereleases.
- Fixed: on Python 3.9–3.11 the cross build stopped on the `distutils` hooks ("needs PyInstaller pre-import hook"). The pre-import hook only matters for setuptools' vendored distutils on 3.12+, and `PyInstaller.utils.hooks.setuptools` is now answered from the Windows wheels.
- A free-threaded Python (`python3.14t`) stops the cross build with a clear reason; the embeddable package is the regular build.
- Two builds running at the same time no longer share temporary download folders in the cache.

Start test

- Under Wine, Python 3.15+ `calendar` (imported by `http.cookiejar`, `requests`, ...) fails with "Invalid format string" because Wine's C runtime rejects the `%OB` format. The start test adds a note to confirm on real Windows.

Tested

- Linux: full test suite (320 tests, including real PyInstaller builds and cross builds started under Wine 11) with Python 3.9.25, 3.10.22, 3.11.18, 3.12.16, 3.13.18, 3.14.10, 3.15.2 and 3.16.0a2.
- Windows Python 3.15.2 and 3.16.0a2 under Wine 11: `pyi-doctor build` of `examples/hello` (onedir, onefile, start test, Inno Setup 7.1.1 download, installer), then the installer was run and the installed app started.

## 2.1.7 - 2026-12-05

Tested on Windows builds (Python 3.12 under Wine 11) with a PySide6 app (`hinge_demo.py`: PySide6, numpy, OpenCV). The onedir, onefile and installer builds were made, the installer was run, and the app was started.

Start test

- An error message box that keeps the app process open now counts as a failure. Before, Qt's "This application failed to start because no Qt platform plugin could be initialized" box was reported as `passed-alive` ("still running after 15s"). Now the start test reads the text of message boxes the app owns and fails within about a second. PyInstaller's own error dialogs are still matched by title.
- When pyi-doctor runs under Wine and a DLL fails to load, the start test adds a note: Wine lacks some Windows system DLLs and APIs (for example `icuuc.dll`, which Qt 6 needs), so confirm the error on real Windows.

Qt apps (PySide6, PyQt6, PySide2, PyQt5)

- The portable step no longer reports the Qt DLLs that PyInstaller leaves out on purpose (`PySidePlugin.dll`, `Qt63DAnimation.dll`, ...) as "native libraries not bundled". `build --fix` no longer adds the whole Qt package to `collect_all`, which made the build much larger. Qt hooks bundle only the Qt modules the app uses.
- New check after the build: the Qt GUI module is bundled but no platform plugin (`plugins/platforms`) is. When importing Qt fails in the building Python, PyInstaller leaves the plugins out without stopping, and the exe cannot open a window. The portable step reports a warning (`qt_platform_missing` in `report.json`) with the action `qt_platform_plugin`, and the Easy tab explains it. Library: `pyi_doctor.natives.qt_platform_missing()`.

## 2.1.6 - 2026-12-05

Packages the app uses when present (imported inside `try`)

- PyInstaller bundles what the building Python has. A package the app imports inside `try` / `except` (for example a virtual camera, a background filter or a GPU runtime) that is missing from that Python was left out without any message, and the exe ran with those features off. New check `optional_imports` (warning) lists them, with the `pip install` command. Packages for other systems are skipped (`winreg`, `pygrabber` and similar on Linux/macOS; `fcntl` and similar on Windows). Library: `pyi_doctor.easy.missing_optional()`.
- Easy tab: before building, such packages are shown with an install button (it installs them into the Python that runs pyi-doctor and continues); pressing the build button again builds without them.
- Tested on Windows (Python 3.12 under Wine 11) with a virtual environment that had only some of the app's packages: the check listed `mediapipe, onnxruntime, pygrabber, pyvirtualcam` as optional and `Pillow` as required.

## 2.1.5 - 2026-12-04

Tested on Windows builds (Python 3.12 under Wine 11) with a 4,000-line OpenCV / CustomTkinter / mediapipe / onnxruntime app, besides Linux.

App that closes and opens again (multiprocessing)

- Fixes the `multiprocessing` runtime hook added in 2.1.4: on Windows it ran the child's work during interpreter shutdown, so `concurrent.futures.ProcessPoolExecutor` failed (`BrokenProcessPool`). Every build adds a small runtime hook for `multiprocessing` (also when a library uses it). Without `multiprocessing.freeze_support()` in the app, each child process started another copy of the app: in a Windows test, plain PyInstaller started the app 204 times in 40 seconds. Now a child runs the app script as `__mp_main__` (functions defined, the `if __name__ == "__main__":` part skipped, as in Python's own spawn children) and then only its work. `Pool`, `ProcessPoolExecutor`, onedir and onefile were tested, with `freeze_support()` missing, inside the main block, or at the top of the script (that last case also fails with plain PyInstaller and works now). Resource tracker and fork server helpers (Linux/macOS) run only their code. Library: `pyi_doctor.portable.write_runtime_hook()`, `FREEZE_SUPPORT_HOOK`.
- New check `relaunch` (warning): the entry script (or a script next to it that it imports) starts `sys.executable` with `subprocess`, `os.exec*` and similar (restart, elevation, `pip install` at run time). In the exe that is the exe itself, so the app opens again. Files that mention `frozen` are skipped. The Easy tab shows it first under "What to do next". Library: `pyi_doctor.autodetect.relaunch_lines()`.

DLLs left out of the build

- Packages the app imports that load a DLL / shared library from their own folder at run time and have no PyInstaller hook are bundled whole (`--collect-all`) automatically. Example: with `mediapipe` 1.x, `mediapipe/tasks/c/libmediapipe.dll` was left out, so its features failed only in the exe (`No module named 'mediapipe.tasks.c'`). The portable step lists them ("bundled whole: ..."). Library: `pyi_doctor.natives`.
- After the build, native libraries of imported packages that are still not in the onedir folder are reported (portable step `warning`, `missing_natives` in `report.json`), with the new automatic action `collect_all` for `build --fix`.
- New setting `collect_all = ["package", ...]` (`--collect-all` for each).

Easy tab

- While the start test runs, the status line says that the app opens for a few seconds and closes by itself. The waiting text no longer says "a minute or two".

## 2.1.4 - 2026-12-04

App that closes and opens again

- Every build adds a small runtime hook for `multiprocessing` (also when a library uses it): without `multiprocessing.freeze_support()` in the app, each child process started a second copy of the app (windows that close and reopen; on Linux/macOS the resource tracker could start copies without end). Now a child runs the app script as `__mp_main__` (functions defined, the `if __name__ == "__main__":` part skipped, as in Python's own spawn children) and then only its work; resource tracker and fork server helpers run only their code. Apps that call `freeze_support()` themselves are not changed. Library: `pyi_doctor.portable.write_runtime_hook()`, `FREEZE_SUPPORT_HOOK`.
- New check `relaunch` (warning): the entry script (or a script next to it that it imports) starts `sys.executable` with `subprocess`, `os.exec*` and similar (restart, elevation, `pip install` at run time). In the exe that is the exe itself, so the app opens again. Files that mention `frozen` are skipped. The Easy tab shows it first under "What to do next". Library: `pyi_doctor.autodetect.relaunch_lines()`.
- Easy tab: while the start test runs, the status line says that the app opens for a few seconds and closes by itself. The waiting text no longer says "a minute or two".

## 2.1.3 - 2026-12-04

- Start test (smoke): when the temporary copy of the exe cannot be deleted afterwards (`PermissionError: [WinError 5] Access is denied: ...\\Temp\\pyi-doctor-smoke-...\\app.exe`, the app or a program it started still running, or an antivirus scan), copies still running from that folder are closed and deletion is retried; if it still fails, the folder is left and removed by a later run (after one hour). Previously the error stopped the build and the window showed it.
- A failure to copy the exe for the start test is reported as a failed start test (`error`) instead of stopping the build.

## 2.1.2 - 2026-12-04

Files in use while building (`PermissionError: [WinError 32] ... base_library.zip`)

- When PyInstaller fails because a file is in use (antivirus scan, OneDrive sync, an open folder window, the previous exe still running), the build is run again in a fresh work folder, up to 3 more times, after closing copies of the app that run from the previous build folder (Windows). Other errors are not retried. Library: `pyi_doctor.portable.is_lock_error()`, `remove_path()`, `stop_running_from()`, `LOCK_RETRIES`; `Artifact.work` is the work folder actually used.
- The previous build is deleted with retries (read-only files included); if a file stays in use, the error says which folder and what to close.
- Script directly in the desktop, downloads, documents or home folder, or a project in a OneDrive / Dropbox / Google Drive / iCloud Drive folder: PyInstaller's build files go to the local cache (`%LOCALAPPDATA%\pyi-doctor\work\<name>-<hash>`, or `$PYI_DOCTOR_CACHE/work/...`) instead of next to the script, unless `work_dir` is set. Output still goes next to the script (`<script>-pyi-doctor/dist` in the desktop and similar folders). Also applied when `[tool.pyi-doctor]` is in such a folder.
- The window no longer asks to move a script on the desktop into its own folder; this is handled automatically. The `folder` check is now info only. When a file is still in use after all retries, the Easy tab says what to close.

## 2.1.1 - 2026-12-03

- When PyInstaller fails, the last lines of its output (from the first error line) are shown in the window (Easy and Advanced tabs) and in the build summary, instead of only "failed with exit code 1". Library: `pyi_doctor.summary.error_lines()`.
- Script directly in the desktop, downloads, documents or home folder: output goes to `<script name>-pyi-doctor/dist` and `.../build` next to it instead of `dist/` and `build/` in that folder, and data folders, license files and unrelated icons there are not guessed. New check `folder` reports it.
- Guessed names drop copy markers added by browsers and Explorer: `webcam_enhancer(7).py` gives `webcam_enhancer`, also `app - Copy`, `앱 - 복사본`.
- New check `imports` (warning): packages the entry script imports (outside `try`) that the build Python does not have, with the pip name (`cv2` -> `opencv-python`). The Easy tab stops before building and offers the install button; after installing it builds right away. Library: `pyi_doctor.easy.missing_imports()`.

## 2.1.0 - 2026-12-03

Window for beginners

- New first tab **Easy** in `pyi-doctor gui` (English and Korean, chosen from the system language, `PYI_DOCTOR_LANG=ko|en`, or the button at the top right): choose a `.py` file or folder, check the name and window/console type, press one button. Runs the quick checks, builds with automatic fixes (up to 3 builds), shows progress, and explains the result in plain words (files to share, antivirus risk level, what to do next). A missing package can be installed with one click (`pip install` into the Python running pyi-doctor), then the build runs again. The former **Build** tab is now **Advanced**. Library: `pyi_doctor.easy`.
- Easy tab settings: icon (*Choose icon...* takes .ico/.png/.jpg and makes an .ico in the project folder), version, made by (publisher), window/console, single exe, automatic fixes; *Save settings* writes `[tool.pyi-doctor]` with a fixed `app_id` (or updates the existing table).
- `pyi-doctor gui PATH` opens PATH in the Easy tab.

Starting the window

- `pyi-doctor` without arguments opens the window when a screen is available (help is printed for AI agents and without a display).
- `pyi-doctor shortcut` (and the window's *Add desktop shortcut* button): desktop shortcut that opens the window (Windows `.lnk` without console window, Linux app-menu entry, macOS `.command`), current user only.
- `pyi-doctor icon PICTURE`: make an `.ico` (square PNG up to 256x256 without extra packages; other pictures with Pillow). Library: `pyi_doctor.icon.to_ico()`.

VirusTotal

- `pyi-doctor scan FILE...` (library: `scan_virustotal()`, `pyi_doctor.virustotal`): looks up files by SHA-256 hash with the VirusTotal API (key from `VT_API_KEY` / `VIRUSTOTAL_API_KEY`) and lists the engines that flag them, each with a false-positive page from VirusTotal's contact list. `--upload` sends files VirusTotal does not know (up to 32 MB) and waits for the analysis (`--wait`); `--fail-on-detection` exits with 1 when any engine flags a file. No new dependency (urllib).
- `build --virustotal lookup|upload` (library: `build_all(..., virustotal=...)`): new `virustotal` step after the diagnosis; detections are added to `report.md` and `av-submission-notes.txt`. New action kinds `virustotal_detection`, `virustotal_error`.
- MCP tool `scan` (hash only unless `upload=true`).

Signing (experimental)

- `pyi-doctor sign FILE...` and `build --sign` (library: `sign_files()`, `pyi_doctor.signing.SignConfig`): Authenticode signing with `signtool` on Windows (.pfx, certificate store thumbprint, Azure Artifact Signing dlib + metadata) or `osslsigncode` on Linux/macOS (.pfx, also for `--target win`). In `build` the exe files are signed before the installer is compiled and the installer afterwards; new `sign` step and action kind `sign_failed`. The .pfx password is read only from `PYI_DOCTOR_SIGN_PASSWORD`; other settings from `--sign-*` options or `PYI_DOCTOR_SIGN_*` variables. `--timestamp-url none` turns timestamping off.

## 2.0.0 - 2026-11-29

No breaking changes to the library API or settings; the major version marks the new AI-agent interface. Risk scores can be higher than in 1.x because of the two new factors.

AI agents

- `pyi-doctor mcp`: Model Context Protocol server on stdin/stdout (no extra dependency) with the tools `check`, `build`, `diagnose`, `inspect`, `compare`, `smoke`, `explain`. Results are the compact `--brief --json` output; logs go to stderr.
- `pyi-doctor build --json`: the result as one JSON object (steps needing attention, risk scores, release folder, actions). Errors with `--json` print `{"ok": false, "error": ...}`.
- Structured next steps: `pyi_doctor.actions.actions_for()` / `actions_for()` return `Action(kind, text, key, value, auto)` with stable kinds (`add_hidden_import`, `add_data`, `install_package`, `fix_data_path`, ...). `next_steps()` now returns their text.
- A module reported missing that is not installed in the build environment now gives `install_package` with the pip name (`cv2` -> `opencv-python`, `PIL` -> `Pillow`, ...) instead of "add it to hidden_imports".
- `pyi-doctor explain KEY`: meaning of a risk factor, action kind, check name or `exit-codes`.
- Longer `quickref` / `llms.txt` with the new commands and the MCP configuration.

Fix loop

- `pyi-doctor build --fix` (library: `build_with_fixes()`): adds modules reported missing by the start test to `hidden_imports` (only when installed) and missing bundled files found in the project folder to `add_data`, then rebuilds, up to `--max-rounds` builds (default 4). Applied fixes are listed in the output and in `report.json` (`project.fixes`).
- `--write` saves the additions to `[tool.pyi-doctor]`; other lines and comments are kept. Without a table, the guessed settings and a new `app_id` are written first. Library: `pyi_doctor.fix.save_settings()`, `save_fixes()`.

Deeper checks

- `pyi-doctor inspect` (library: `inspect_bundle()`): reads the archive inside any PyInstaller exe without running it (also a Windows exe on Linux/macOS): Python version and library, entry scripts, runtime options, PYZ module list, binaries, data files, largest parts (onedir: `_internal` sizes), large packages often bundled by accident, and modules also common in malicious tools.
- `pyi-doctor compare OLD NEW` (library: `compare_builds()`): size and risk score change, risk factors, modules, binaries and sensitive modules added or removed.
- Antivirus diagnosis: new factors `wx_section` (+10, a PE section that is both writable and executable; not counted together with UPX) and `sensitive_modules` (+10, bundled modules such as `pynput`, `keyboard`, `browser_cookie3`, `win32crypt`, `mss`). `Diagnosis.bundle` holds a short summary of the contents; it is shown in the CLI, the window and `report.md`. `PEInfo.wx_sections`, `Section.characteristics`.

## 1.9.0 - 2026-11-25

- Antivirus diagnosis: the prebuilt-bootloader factor is now decided from the exe itself. Its `.text` (code) section is compared with the stock PyInstaller Windows bootloaders found on this machine (the installed PyInstaller and the `win_amd64` wheels cached by `--target win`); reference files are used only when they match their wheel RECORD hash. Previously the factor reflected the PyInstaller of the current environment, so the same exe could score differently on another machine (for example 25 MEDIUM vs 15 LOW).
- No match gives `bootloader: unknown` with a note, and the factor is not scored (the exe may use a rebuilt bootloader or a PyInstaller version not present on this machine).
- Library: `antivirus.stock_bootloaders()`, `antivirus.exe_bootloader_status()`, `PEInfo.text_sha256`. `diagnose(..., bootloader=None)` (default) uses the new check; passing a string keeps the old behaviour. `bootloader_status()` is unchanged and still describes the environment.
- Diagnose output (CLI, window, report) drops "(PyInstaller in this environment)" after the bootloader value.
- Fixes the Windows test that made the 1.8.0 release workflow fail before upload, so 1.8.0 was not published to PyPI; its changes (automatic Inno Setup download) ship with this release.
- CI: Python 3.9 unit tests on Linux run on `ubuntu-24.04` (setup-python has no 3.9 for Ubuntu 26.04).

## 1.8.0 - 2026-11-20

- Installer without a separate Inno Setup install: on Windows, when no `ISCC.exe` is found, `build` downloads the Inno Setup 7.1.1 installer from the official jrsoftware/issrc GitHub release, checks its SHA-256 against a pinned value and runs it in portable, current-user mode (`/VERYSILENT /CURRENTUSER /PORTABLE=1`) into `~/.cache/pyi-doctor/inno-setup` (or `PYI_DOCTOR_CACHE`). No administrator rights are requested; later builds reuse the unpacked copy. Library: `pyi_doctor.installer.ensure_iscc()`, `build_all(..., inno_download=...)`, `build_installer(..., download=...)`.
- Turn the download off with `pyi-doctor build --no-inno-download`, `inno_download=False` or `PYI_DOCTOR_NO_INNO_DOWNLOAD=1`; the installer step is then skipped as before.
- `find_iscc()` also looks in the default Inno Setup 7 folders and the pyi-doctor cache.
- `check` reports a missing Inno Setup as info (it will be downloaded) instead of a warning, unless the download is turned off.
- CI: the Windows integration job downloads and unpacks the pinned Inno Setup into a temporary cache (`test_real_download_and_unpack`); the Chocolatey install step is removed.

## 1.7.0 - 2026-11-15

- README (English and Korean): measured time and output size of an AI-agent build with brief output (`quickref` + `check` + `build`: about 15 s and 1,311 characters on the bundled example, against 21,721 characters when reading the README and full output). This updates the PyPI project page; no code changes since 1.6.0.

## 1.6.0 - 2026-11-15

- Zero-config: without `[tool.pyi-doctor]`, entry script, name, version, console/window mode, icon, license file and data folders are guessed from the project folder and printed. `pyi-doctor build [PATH]` accepts an entry script, project folder or `pyproject.toml`. Library: `Project.load()`, `Project.from_folder()`, `Project.detected`, `detect()`. `from_pyproject()` guesses a missing `entry`.
- New command `pyi-doctor check` (library: `check()`): quick checks of PyInstaller, virtual environment, Inno Setup, entry script syntax, icon (valid `.ico`, 256x256), `app_id`, publisher, missing files and cross-build limits, each with what to change. `build` runs them first and stops on problems that would make PyInstaller fail (`--no-check` skips).
- `pyi-doctor init` fills the block from the project folder and adds a new fixed `app_id`; keys already in `[project]` are left out. `--entry` picks the script.
- Build summary with release files and next steps (CLI and window).
- Brief output for AI coding agents and CI logs: `--brief` on `build`, `check`, `diagnose`, `smoke`; compact `--json`. On automatically when an agent environment variable is set (`AI_AGENT`, `CLAUDECODE`, ...); `PYI_DOCTOR_BRIEF=0/1` overrides. New `pyi-doctor quickref` and `llms.txt`.
- `build` options `--icon`, `--publisher`, `--display-name`, `--console/--no-console`, `--open`.
- "did you mean" suggestions for unknown settings and installer languages.
- Window: *Open project folder...*, entry script fills empty fields, *Check*, *Save settings*, *Open report*, summary after the build, last form restored; `pyi-doctor gui [PATH]`.

## 1.5.0 - 2026-11-15

- New setting `display_name`: the name shown in the installer, Start menu, default install folder, Apps list and the exe's ProductName. Previously these always used `name` (the exe file name), so an exe named `MY_APP` showed as `MY_APP` everywhere. Defaults to `name`; also in the desktop window.
- New setting `installer_name`: installer file name template with `{name}`, `{version}`, `{display_name}` (default unchanged: `{name}-{version}-setup`). Lets an existing update channel that expects a fixed file name keep working.
- `app_id` now also accepts a non-GUID AppId, as Inno Setup does, so an app first released with a hand-written script can be upgraded in place. Braces and control characters are rejected.

## 1.4.0 - 2026-11-15

- Desktop window (tkinter, no new dependency): `pyi-doctor gui`, `pyi-doctor-gui` or `python -m pyi_doctor.gui`. Build tab runs `build_all()` with a live log (form fields or a loaded `pyproject.toml`, step check boxes, Windows cross-build target); Diagnose tab scores any `.exe`.
- Form helpers usable without a display: `pyi_doctor.gui.project_from_form()`, `build_kwargs()`, `form_from_project()`.
- CLI `diagnose` output now shares its formatting with the window (`gui.diagnosis_lines`); text unchanged.

## 1.3.0 - 2026-11-11

- Experimental: build a PyInstaller-format Windows x64 exe on Linux/macOS without Wine: `pyi-doctor build --target win`, `build_windows()`, `build_all(..., target="win")`. Uses the python.org Windows embeddable package, the `win_amd64` PyInstaller wheel (bootloader) and `win_amd64` / pure-Python wheels; modules via PyInstaller's modulegraph, DLLs via `pefile`, hooks answered from the unpacked files; icon, version information and manifest written as PE resources in pure Python. Stops with `CrossBuildUnsupported` (list of reasons) when the app is outside the supported scope.
- Writes an Inno Setup script with relative paths (`dist/<name>.iss`) for compiling on Windows.
- New setting `requirements` (defaults to `[project].dependencies`); CLI `-r/--requirements`, `--python-version`.
- Example workflow `examples/github-actions/cross-build-windows.yml` (build on Linux, start test on Windows); CI runs the same.
- New dependency: `pefile`.

## 1.2.0 - 2026-11-08

- Version bump to publish the 1.1.0 changes to PyPI (the 1.1.0 release did not reach PyPI because its tag did not match the package version). No code changes.

## 1.1.0 - 2026-10-29

- CLI: `pyi-doctor diagnose --icon / --no-icon` to include the default-icon factor (previously always skipped on the command line).
- `diagnose(..., expect_pyinstaller=False)`: skips the "no PyInstaller archive marker" note; `build_all` uses it for the Inno Setup installer, so the report no longer shows that note for every installer.
- Python 3.14 added to classifiers and the CI matrix.
- CI/release workflows: GitHub Actions updated to Node 24 versions (checkout v7, setup-python v7, upload-artifact v7, download-artifact v8).
- Removed unused imports in tests.

## 1.0.0 - 2026-10-24

First release.

- `build_all()` pipeline: PyInstaller onedir (+ optional onefile) build, Inno Setup installer, smoke test, antivirus risk-factor diagnosis, third-party license notices, CycloneDX 1.5 SBOM, release folder with SHA256 checksums, report (Markdown/JSON) and false-positive submission notes.
- Pure-Python PE reader (sections, resources, signature directory, PyInstaller archive marker).
- Optional Microsoft Defender scan via `MpCmdRun.exe` (Windows).
- Optional upload to GitHub Releases via the GitHub CLI.
- CLI: `build`, `diagnose`, `smoke`, `iss`, `init`.
- Configuration from `[tool.pyi-doctor]` in `pyproject.toml`.
