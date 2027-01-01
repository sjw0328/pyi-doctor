# PyInstaller exe says a module is missing: fix hidden imports

A PyInstaller build can miss modules that are imported by name at run time, for example through strings or dynamic imports. The exe then fails with an error such as `ModuleNotFoundError`.

## Steps

Let pyi-doctor find the missing modules and rebuild:

```bash
pyi-doctor build --fix --write
```

The command starts the app, reads the errors, adds the missing modules to `hidden_imports`, or bundled files to `add_data`, and rebuilds. It repeats up to 4 builds. `--write` saves the additions to `pyproject.toml`.

To set the values yourself, create the settings block first:

```bash
pyi-doctor init --write
```

Then add the module name to `hidden_imports` under `[tool.pyi-doctor]`.

## What `--fix` does and does not do

- It adds `hidden_imports` for modules that are installed in the build environment.
- It adds `add_data` for files found in the project folder.
- It does not edit your code.
- A file opened relative to the working folder is reported but not fixed automatically.

Review the added settings before you commit them.

## Status

## Verified here

- Environment: Linux, pyi-doctor 2.3.3.
- Sample: a script that imports a module by name at run time. The module (`pefile`) was installed in the build environment but not imported statically, so the first build did not include it.
- Command: `pyi-doctor build main.py --fix --json`, without `--write`.
- Result: the start test reported the module as missing, `--fix` applied `hidden_imports = ["pefile"]`, and the rebuilt exe printed `loaded pefile`. `pyproject.toml` was not changed.
- Not verified: the same flow on Windows.

pyi-doctor is rule-based and may miss problems. The software is provided "AS IS" under the MIT License.
