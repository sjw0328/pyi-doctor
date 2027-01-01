# See what is inside a PyInstaller exe without running it

Useful when the exe is larger than expected, when a module seems to be missing, or when you want to know what changed between two releases.

## List the contents

```bash
pip install pyi-doctor
pyi-doctor inspect MyApp.exe
```

```
cross.exe
  layout: onedir, Python 3.13 (python313.dll), total 19.3 MB in 46 file(s)
  entry scripts: main
  modules: 245 (89 top-level), binaries: 21, data files: 24
  largest:
    python313.dll                               5.9 MB  (1 files)
    libcrypto-3.dll                             5.7 MB  (1 files)
    libssl-3.dll                                1.2 MB  (1 files)
    base_library.zip                            1.2 MB  (1 files)
```

It works with single-file exes and with app folders, for example `pyi-doctor inspect dist/portable/MyApp`. The file is only read, not started, so you can look at a Windows exe on Linux or macOS.

## Is a certain module in there?

`--json` prints the result as JSON, which you can search.

Linux or macOS:

```bash
pyi-doctor inspect MyApp.exe --json --no-brief | grep yaml
```

Windows (cmd):

```bat
pyi-doctor inspect MyApp.exe --json --no-brief | findstr yaml
```

No match means that the module was not found in the module list. See [guide 3](03-pyinstaller-missing-module-error.md) for how to add it.

## Make the exe smaller

Look at the `largest` list. If it shows a package your app does not use, such as NumPy or Qt, leave it out:

```toml
[tool.pyi-doctor]
excludes = ["numpy"]
```

With plain PyInstaller this is `--exclude-module numpy`. Start the app afterwards, because another package may need the one you removed. Building in a fresh virtual environment with only your app's packages often helps as well.

## Compare two builds

```bash
pyi-doctor compare old/MyApp.exe new/MyApp.exe
```

After adding PyYAML to the example above:

```
size: 19.3 MB -> 19.6 MB (+339.3 KB)
risk score: 25 -> 25 (+0)
modules added: yaml
binaries added: _yaml.cp313-win_amd64.pyd
```

Run this before a release to notice a dependency update that pulled in something new.

## Limits

- It reads archives made by PyInstaller 4.x to 6.x. Other layouts are reported as not readable.
- It lists what is bundled. It does not show your source code, and it does not tell you whether a file is safe.

## Tested

pyi-doctor 2.3.3 on Linux with Python 3.13. The output above is from a Windows exe built with `--target win`.

## Related

- [PyInstaller exe flagged as a virus](02-pyinstaller-antivirus-false-positive.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems.</sub>
