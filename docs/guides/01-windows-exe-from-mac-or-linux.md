# Build a Windows exe from macOS or Linux with PyInstaller

PyInstaller does not cross-compile. It produces an application for the operating system on which it runs. A Windows executable therefore normally requires a Windows PC, a Windows CI runner or Wine.

`pyi-doctor build --target win` builds a PyInstaller-format Windows executable on Linux or macOS without Wine. This feature is experimental.

## Quick start

```bash
pip install pyi-doctor
pyi-doctor build main.py --target win -r requirements.txt
```

The `-r requirements.txt` option can be omitted if the application uses only the standard library.

Example output for a script that imports `requests` (abridged):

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

## Output files

| Path | Description |
| --- | --- |
| `dist/release/<app>-<version>-portable-win64.zip` | The application folder as a zip archive. |
| `dist/onefile/<app>.exe` | A single-file executable. Created only with `--onefile`. |
| `dist/<app>.iss` | An Inno Setup script. Compiling it on Windows produces a `setup.exe`. |

The executable in the folder build requires the adjacent `_internal` folder. Distribute the zip archive rather than the executable alone.

## Testing on Windows

The cross build does not start the executable. Test it on Windows before distribution. If no Windows PC is available, a GitHub Actions runner can be used: [cross-build-windows.yml](../../examples/github-actions/cross-build-windows.yml) builds on Ubuntu and then starts the executable on a Windows runner.

## Limitations and alternatives

| Condition | Recommended action |
| --- | --- |
| The application uses tkinter or customtkinter | Build on Windows. The build stops with `tkinter cannot be cross-built`. |
| A package has no `win_amd64` or pure-Python wheel on PyPI | Build on Windows or use an alternative package. |
| The target is 32-bit or ARM64 Windows | Not supported. Only 64-bit Windows (x64) is available. |
| The application uses `multiprocessing` | Call `multiprocessing.freeze_support()` at the start of the main block. See [guide 5](05-pyinstaller-multiprocessing-reopens-app.md). |
| The configuration uses `pyinstaller_args` or a PNG icon | Not supported by the cross build. Use an `.ico` file for the icon. |
| A different Python version is required | Specify it, for example with `--python 3.11`. See [guide 8](08-pyinstaller-specific-python-version.md). |

## Tested

pyi-doctor 2.3.3 on Linux with Python 3.13. A script that uses `requests` was built in folder and single-file form, and both executables started under Wine 9. Building on macOS and running the files on a Windows PC were not tested.

## Related

- [Make a Windows setup.exe installer](04-windows-installer-from-python-app.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems; verify the output before distribution.</sub>
