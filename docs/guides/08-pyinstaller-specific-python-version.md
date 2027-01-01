# Build a PyInstaller exe with a specific Python version

An exe contains the Python version that built it. pyi-doctor's `--python` option picks that version without changing the Python that runs pyi-doctor.

## Steps

```bash
pyi-doctor build --python 3.14          # newest 3.14.x
pyi-doctor build --python 3.12.10       # an exact release
pyi-doctor build --python 3.11 --target win   # Windows cross build with Python 3.11
```

pyi-doctor uses an installed copy of that Python, or downloads one with uv. The first build with a version needs network access.

## Notes

- A prerelease such as `3.16.0a2` is not for distribution.
- Packages that are imported only by other modules of the app, or that have a different name from their pip name, are not detected. List them in `requirements`.
- The library form is `pyi_doctor.pyswitch.run_build("3.14", ["--onefile"], project)`.

## Verified here

- Environment: Linux, pyi-doctor 2.3.3, run from Python 3.13.
- Command: `pyi-doctor build main.py --python 3.12`
- Result: the built program printed `python (3, 12)`.
- Not verified: Windows, prereleases, and `--target win` with `--python`.

pyi-doctor is rule-based and may miss problems. The software is provided "AS IS" under the MIT License.
