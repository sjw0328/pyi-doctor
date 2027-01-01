# PyInstaller: ModuleNotFoundError or missing file in the exe

The script runs with `python main.py`, but the exe stops with something like this:

```
ModuleNotFoundError: No module named 'yaml'
[PYI-30348:ERROR] Failed to execute script 'main' due to unhandled exception!
```

PyInstaller finds modules by reading `import` statements. A module loaded by name at run time, for example with `importlib.import_module(name)` or by a plugin system, is not visible to it. Data files are not bundled by themselves either.

## Fix it automatically

```bash
pip install pyi-doctor
pyi-doctor build main.py --fix --write
```

This builds the app, starts it, reads the error, adds what is missing and builds again, up to 4 times. Output (shortened):

```
[FAILED ] smoke: onedir: failed (exited with code 1 (expected 0))
fix: hidden_imports += 'yaml'
--- fix round 2: rebuilding with 1 fix(es) applied ---
[OK     ] smoke: onedir: passed-exit (the app ended by itself, code 0)
fixed: hidden_imports += yaml
saved to pyproject.toml
```

`--write` saves the additions to `pyproject.toml`. If the file has no `[tool.pyi-doctor]` table yet, a full one is added. Check its `version` and `publisher` values, because they can be placeholders. Without `--write`, the fix applies to this build only.

The build starts your app. If starting it has side effects, such as sending data, use the manual way.

## Fix it by hand

With plain PyInstaller:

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

## The module is still missing

Check that it is installed in the environment that runs the build:

```bash
python -c "import yaml"
```

If this fails, install the package there first. PyInstaller can bundle only what that Python can import.

## The missing thing is a data file

`FileNotFoundError` in the exe usually has one of two causes.

**The file is not in the build.** `--fix` adds it to `add_data` when it finds the file in the project folder. With plain PyInstaller 6, use `--add-data "messages.txt:."`.

**The path depends on the working folder.** `open("messages.txt")` looks in the folder the user starts the exe from. pyi-doctor reports this but does not edit your code. Build the path from the script instead:

```python
from pathlib import Path

path = Path(__file__).parent / "messages.txt"
```

This works both in `python main.py` and in the exe, once the file is bundled.

## Limits

- Only errors that appear while the app starts are found. A module loaded after a button click can still be missing.
- `--fix` adds modules that are installed in the build environment and files that are in the project folder.

## Tested

pyi-doctor 2.3.3. The missing module case was run on Linux (Python 3.13) and with Windows Python 3.11 under Wine 9. The data file cases were run on Linux. Not tested for this page: a Windows PC.

## Related

- [See what is inside a PyInstaller exe](07-inspect-pyinstaller-exe-contents.md), to check whether a module was bundled
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems; review the added settings before you commit them.</sub>
