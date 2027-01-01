# Build a PyInstaller exe with a specific Python version

An exe contains the Python that built it. To ship Python 3.12, the build has to run on Python 3.12, which normally means installing it, making a virtual environment and installing your packages again.

`--python` does these steps for you.

## Quick start

```bash
pip install pyi-doctor
pyi-doctor build main.py --python 3.12
```

pyi-doctor uses Python 3.12 if it is installed, and otherwise downloads it with [uv](https://docs.astral.sh/uv/). Then it makes a separate build environment with PyInstaller and your packages. Your own Python is not changed. The first build with a version needs network access; the environment is reused after that.

Check the result without running it:

```
$ pyi-doctor inspect dist/portable/MyApp
  layout: onedir, Python 3.12 (libpython3.12.so.1.0), total 27.8 MB in 32 file(s)
```

## Choose the version

| Option | What you get |
| --- | --- |
| `--python 3.14` | Python 3.14.x. An installed 3.14 is used first, whatever its patch version. |
| `--python 3.12.10` | That exact release |
| `--python 3.11 --target win` | A Windows exe with Python 3.11, built on Linux or macOS ([guide 1](01-windows-exe-from-mac-or-linux.md)) |

`--python` and `--python-version` are different. `--python-version X.Y.Z` is only for `--target win`. It chooses the patch release of the Windows files and has to match the X.Y of the Python that runs the build. In most cases `--python` is the one you want.

## Your packages

These are installed into the build environment:

- third-party packages that the entry script imports
- `requirements` in `[tool.pyi-doctor]`
- `requirements.txt` in the project folder, and files given with `-r`

A package that only another module of your app imports, or whose pip name differs from its import name, can be missed. List it yourself:

```toml
[tool.pyi-doctor]
requirements = ["PyYAML", "requests"]
```

## Which version to choose

- **Older Windows:** Python 3.9 and later do not run on Windows 7.
- **A package has no wheel for the newest Python:** use the version before it. A package that cannot be installed is skipped with a warning, so read the build output.
- **Prereleases** such as `3.16.0a2` work for testing, but are not meant for distribution.
- **Running pyi-doctor on Python 3.16 or later:** the build switches to 3.14 by default. `--no-python-switch` turns this off.

## Tested

pyi-doctor 2.3.3 on Linux, run from Python 3.13. `--python 3.12` used an installed 3.12.3, and the program reported that version. `--python 3.11 --target win` downloaded the 3.11.9 Windows files, and the exe reported 3.11.9 under Wine 9. Not tested for this page: `--python` on a Windows PC, and prereleases.

## Related

- [PyInstaller: ModuleNotFoundError in the exe](03-pyinstaller-missing-module-error.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems.</sub>
