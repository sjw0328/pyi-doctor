# Inspect the contents of a PyInstaller exe without running it

Inspecting an executable helps to determine why it is larger than expected, whether a module is missing and what changed between two releases.

## Listing the contents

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

The command accepts single-file executables and application folders, for example `pyi-doctor inspect dist/portable/MyApp`. The file is read but not executed, so Windows executables can also be inspected on Linux and macOS.

## Searching for a module

The `--json` option prints the result in JSON format, which can be searched.

Linux or macOS:

```bash
pyi-doctor inspect MyApp.exe --json --no-brief | grep yaml
```

Windows (cmd):

```bat
pyi-doctor inspect MyApp.exe --json --no-brief | findstr yaml
```

If there is no match, the module was not found in the archive. [Guide 3](03-pyinstaller-missing-module-error.md) describes how to add it.

## Reducing the size

If the `largest` list contains a package that the application does not use, such as NumPy or Qt, exclude it:

```toml
[tool.pyi-doctor]
excludes = ["numpy"]
```

The equivalent PyInstaller option is `--exclude-module numpy`. Test the application afterwards, because another package may depend on the excluded one. Building in a clean virtual environment that contains only the required packages can also reduce the size.

## Comparing two builds

```bash
pyi-doctor compare old/MyApp.exe new/MyApp.exe
```

Example output after PyYAML was added to the application above:

```
size: 19.3 MB -> 19.6 MB (+339.3 KB)
risk score: 25 -> 25 (+0)
modules added: yaml
binaries added: _yaml.cp313-win_amd64.pyd
```

Comparing builds before a release helps to identify components introduced by dependency updates.

## Limits

- The command reads archives created by PyInstaller 4.x to 6.x. Other layouts are reported as not readable.
- The command lists bundled components. It does not display source code or determine whether a file is safe.

## Tested

pyi-doctor 2.3.3 on Linux with Python 3.13. The output above was taken from a Windows executable built with `--target win`.

## Related

- [PyInstaller exe flagged as a virus](02-pyinstaller-antivirus-false-positive.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems.</sub>
