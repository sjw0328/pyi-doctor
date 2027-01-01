# See what is inside a PyInstaller exe without running it

`pyi-doctor inspect` reads the archive inside a PyInstaller exe and lists what it bundles. It does not run the exe.

## Steps

Inspect an exe or an onedir folder:

```bash
pyi-doctor inspect dist/portable/MyApp
pyi-doctor inspect MyApp.exe
```

Compare two builds to see what changed:

```bash
pyi-doctor compare old/MyApp.exe new/MyApp.exe
```

## Verified here

- Environment: Linux, pyi-doctor 2.3.3.
- Command: `pyi-doctor inspect dist/portable/sample-app/sample-app.exe`
- Output: the exe was reported as an onedir build with Python 3.13, 174 modules, 17 binaries, 1 data file and 18.1 MB in total. The largest parts were `python313.dll`, `libcrypto-3.dll` and `libssl-3.dll`.

## Limits

- `inspect` reads PyInstaller 4.x to 6.x archives. Other layouts are reported as not readable.
- The list of modules that are common in malicious tools is short and fixed. Its absence says nothing about how a scanner will judge the file.

pyi-doctor is rule-based and may miss problems. The software is provided "AS IS" under the MIT License.
