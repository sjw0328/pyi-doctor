# Build a Windows exe from macOS or Linux with PyInstaller

PyInstaller does not cross-compile: run it on a Mac and you get a Mac app, run it on Linux and you get a Linux program. The usual ways around this are a Windows PC, a Windows CI runner or Wine.

`pyi-doctor build --target win` is another option. It builds a PyInstaller-format Windows exe on Linux or macOS without Wine. The feature is experimental.

## Quick start

```bash
pip install pyi-doctor
pyi-doctor build main.py --target win -r requirements.txt
```

Leave out `-r requirements.txt` if the app uses only the standard library.

The output for a small script that imports `requests` (shortened):

```
Building cross 0.1.0 (onedir, Windows cross build) ...
Downloading Windows embeddable Python 3.13.17 ...
Downloading PyInstaller 6.22.3 Windows wheel ...
Downloading win_amd64 wheels for 2 requirement(s) ...
[OK     ] portable: dist/portable/cross
[SKIPPED] smoke: cross build: start the exe on Windows
[SKIPPED] installer: Inno Setup runs on Windows; script with relative paths written to dist/cross.iss
[OK     ] release: dist/release
```

```
$ file dist/portable/cross/cross.exe
PE32+ executable (console) x86-64, for MS Windows, 7 sections
```

## What to share

| Path | What it is |
| --- | --- |
| `dist/release/<app>-<version>-portable-win64.zip` | The app folder as a zip. Users unzip it and start the exe. |
| `dist/onefile/<app>.exe` | A single exe, only with `--onefile`. |
| `dist/<app>.iss` | Inno Setup script. Compile it on Windows to get a `setup.exe`. |

In the folder build, the exe needs the `_internal` folder next to it. Share the zip, not the exe alone.

## Test it on Windows before you share it

The cross build does not start the exe. Without a Windows PC, a GitHub Actions runner can do it: [cross-build-windows.yml](../../examples/github-actions/cross-build-windows.yml) builds on Ubuntu, then starts the exe on a Windows runner.

## When it does not work

| Situation | What to do |
| --- | --- |
| The app uses tkinter or customtkinter | Build on Windows. The build stops with `tkinter cannot be cross-built`. |
| A package has no `win_amd64` or pure-Python wheel on PyPI | Build on Windows, or use another package. |
| You need 32-bit or ARM64 Windows | Not supported. The target is 64-bit Windows (x64). |
| The app uses `multiprocessing` | Call `multiprocessing.freeze_support()` first in the main block. See [guide 5](05-pyinstaller-multiprocessing-reopens-app.md). |
| You use `pyinstaller_args` or a PNG icon | Not supported by the cross build. Use an `.ico` icon. |
| You need another Python version in the exe | Add `--python 3.11`. See [guide 8](08-pyinstaller-specific-python-version.md). |

## Tested

pyi-doctor 2.3.3 on Linux with Python 3.13. A script using `requests` was built as a folder and as a single file, and both started under Wine 9. Not tested for this page: building on macOS, and starting these files on a Windows PC.

## Related

- [Make a Windows setup.exe installer](04-windows-installer-from-python-app.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems; check the output before you distribute it.</sub>
