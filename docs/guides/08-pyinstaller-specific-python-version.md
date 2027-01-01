# Build a PyInstaller exe with a specific Python version

A PyInstaller executable contains the Python version used for the build. To distribute an application with Python 3.12, the build must run on Python 3.12. This normally requires installing that version, creating a virtual environment and reinstalling the packages.

The `--python` option automates these steps.

## Quick start

```bash
pip install pyi-doctor
pyi-doctor build main.py --python 3.12
```

pyi-doctor uses an installed copy of Python 3.12 or, if none is found, downloads it with [uv](https://docs.astral.sh/uv/). It then creates a separate build environment with PyInstaller and the application's packages. The Python installation that runs pyi-doctor is not changed. The first build with a given version requires network access; later builds reuse the environment.

The Python version of the result can be checked without running it:

```
$ pyi-doctor inspect dist/portable/MyApp
  layout: onedir, Python 3.12 (libpython3.12.so.1.0), total 27.8 MB in 32 file(s)
```

## Version options

| Option | Result |
| --- | --- |
| `--python 3.14` | Python 3.14.x. An installed 3.14 release takes precedence, regardless of its patch version. |
| `--python 3.12.10` | That exact release |
| `--python 3.11 --target win` | A Windows executable with Python 3.11, built on Linux or macOS ([guide 1](01-windows-exe-from-mac-or-linux.md)) |

The `--python-version X.Y.Z` option is separate from `--python` and applies only to `--target win`. It selects the patch release of the Windows files and must match the X.Y version of the Python that runs the build. In most cases, `--python` is the appropriate option.

## Application packages

The following packages are installed in the build environment:

- third-party packages that the entry script imports
- `requirements` in `[tool.pyi-doctor]`
- `requirements.txt` in the project folder, and files given with `-r`

Packages that are imported only by other modules of the application, or whose pip name differs from the import name, may not be detected. Specify them explicitly:

```toml
[tool.pyi-doctor]
requirements = ["PyYAML", "requests"]
```

## Selecting a version

- **Older Windows:** Python 3.9 and later do not run on Windows 7.
- **Packages without a wheel for the newest Python:** use an earlier Python version. Packages that cannot be installed are skipped with a warning in the build output.
- **Prereleases:** versions such as `3.16.0a2` are intended for testing, not for distribution.
- **Python 3.16 or later:** if pyi-doctor runs on one of these versions, the build uses Python 3.14 by default. The `--no-python-switch` option disables this behavior.

## Tested

pyi-doctor 2.3.3 on Linux, run from Python 3.13. `--python 3.12` used an installed 3.12.3, and the program reported that version. `--python 3.11 --target win` downloaded the 3.11.9 Windows files, and the exe reported 3.11.9 under Wine 9. The `--python` option on a Windows PC and prerelease versions were not tested.

## Related

- [PyInstaller: ModuleNotFoundError or missing file in the exe](03-pyinstaller-missing-module-error.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems.</sub>
