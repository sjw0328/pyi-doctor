# PyInstaller: ModuleNotFoundError or missing file in the exe

A script that runs correctly with `python main.py` can fail after packaging with an error such as the following:

```
ModuleNotFoundError: No module named 'yaml'
[PYI-30348:ERROR] Failed to execute script 'main' due to unhandled exception!
```

PyInstaller finds modules by reading `import` statements. A module loaded by name at run time, for example with `importlib.import_module(name)` or by a plugin system, is not detected. Data files are also not bundled unless they are specified.

## Automatic correction

```bash
pip install pyi-doctor
pyi-doctor build main.py --fix --write
```

The command builds and starts the application, reads the error, adds the missing item and rebuilds, with a maximum of four builds. Example output (abridged):

```
[FAILED ] smoke: onedir: failed (exited with code 1 (expected 0))
fix: hidden_imports += 'yaml'
--- fix round 2: rebuilding with 1 fix(es) applied ---
[OK     ] smoke: onedir: passed-exit (the app ended by itself, code 0)
fixed: hidden_imports += yaml
saved to pyproject.toml
```

`--write` saves the additions to `pyproject.toml`. If the file has no `[tool.pyi-doctor]` table, a complete table is added. Review its `version` and `publisher` values, which may be placeholders. Without `--write`, the correction applies to the current build only.

The build process starts the application. If startup has side effects, such as sending data, use the manual method instead.

## Manual correction

With PyInstaller:

```bash
pyinstaller --hidden-import yaml main.py
```

With pyi-doctor, in `pyproject.toml`:

```toml
[tool.pyi-doctor]
entry = "main.py"
name = "MyApp"
hidden_imports = ["yaml"]
add_data = ["messages.txt=."]
```

Use the import name (`yaml`), not the pip name (`PyYAML`).

## If the module is still missing

Confirm that the module is installed in the build environment:

```bash
python -c "import yaml"
```

If this command fails, install the package in that environment first. PyInstaller can bundle only modules that the build Python can import.

## Missing data files

A `FileNotFoundError` in the packaged application usually has one of two causes.

**The file is not bundled.** The `--fix` option adds it to `add_data` if the file exists in the project folder. With PyInstaller 6, use `--add-data "messages.txt:."`.

**The path is relative to the working directory.** `open("messages.txt")` searches the directory from which the application is started. pyi-doctor reports this case but does not modify source code. Derive the path from the script location instead:

```python
from pathlib import Path

path = Path(__file__).parent / "messages.txt"
```

This path is valid both for `python main.py` and for the packaged application, provided that the file is bundled.

## Limits

- Only errors that occur during startup are detected. Modules loaded later, for example after user input, can still be missing.
- `--fix` adds modules that are installed in the build environment and files that are in the project folder.

## Tested

pyi-doctor 2.3.3. The missing module case was tested on Linux (Python 3.13) and with Windows Python 3.11 under Wine 9. The data file cases were tested on Linux. A Windows PC was not tested.

## Related

- [Inspect the contents of a PyInstaller exe](07-inspect-pyinstaller-exe-contents.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems; review the added settings before committing them.</sub>
