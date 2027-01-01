# Build a Windows exe from macOS or Linux with PyInstaller

PyInstaller normally needs a Windows machine (or Wine) to build a Windows exe. pyi-doctor has an experimental option that builds a PyInstaller-format Windows exe on Linux or macOS without Wine.

## Steps

```bash
pip install pyi-doctor
pyi-doctor build --target win -r requirements.txt
```

`-r requirements.txt` lists the packages your app needs. The Windows wheels for them are fetched for the build.

When the Python version of the build matters, add `--python-version X.Y.Z` (it must match the Python that runs the build, at the X.Y level).

## What you get

- A Windows exe in `dist/portable/<app>/`
- A portable zip and a release folder with checksums and a report
- An Inno Setup `.iss` script. The installer itself is compiled only on Windows.

## Verified here

- Environment: Linux, pyi-doctor 2.3.3, a one-file sample script that uses only the standard library.
- Result: `sample-app.exe` was produced. `file` reported it as a PE32+ executable for x86-64 Windows.
- Not verified: the exe was not started. The smoke test is skipped for cross builds. Run the exe on a Windows PC before you rely on it.

## Limits

- The cross build is experimental. It does not start the exe, and it is not checked against every PyInstaller hook.
- `pyinstaller_args` and PNG icons are not supported by the cross build.
- The Windows installer is not compiled on Linux or macOS.

pyi-doctor is rule-based and may miss problems. Check the output yourself. The software is provided "AS IS" under the MIT License.
