# PyInstaller exe starts repeatedly when multiprocessing is used

A packaged application that uses `multiprocessing` can start repeatedly or open additional windows, although the same code runs correctly with `python main.py`.

On Windows, `multiprocessing` creates each worker process by running `sys.executable`. In a standard Python installation, this is `python.exe`. In a PyInstaller executable, it is the application itself. Each worker therefore starts the entire application, which in turn creates further workers.

To stop an application in this state, use Task Manager or run `taskkill /F /IM MyApp.exe` in a command prompt. This command terminates all running instances, and unsaved work is lost.

## Correction in the source code

Call `freeze_support()` at the start of the main block:

```python
import multiprocessing


def square(n):
    return n * n


if __name__ == "__main__":
    multiprocessing.freeze_support()
    with multiprocessing.Pool(2) as pool:
        print(pool.map(square, [1, 2, 3]))
```

Code that creates windows should also be placed inside the main block. Code outside the block runs in every worker process.

## Correction at build time

```bash
pip install pyi-doctor
pyi-doctor build main.py
```

Native builds include a runtime hook that is designed to limit each worker process to its assigned work, even if the application does not call `freeze_support()`. The hook also applies to workers started by a library.

**The Windows cross build does not add this hook** (`--target win`, version 2.3.3). Applications built this way must call `freeze_support()`.

## Comparison

The example above was built without `freeze_support()`, except where noted, and with a `print` statement outside the main block to count the number of starts. Processes that did not finish were terminated after 15 seconds.

| Build | Result |
| --- | --- |
| `pyinstaller main.py` | The application started 89 times and did not print the result. |
| `pyi-doctor build` | The application started once with two workers and printed `[1, 4, 9]`. |
| `pyi-doctor build --target win` | The application started 77 times and did not print the result. |
| `pyi-doctor build --target win`, with `freeze_support()` | The application printed `[1, 4, 9]`. |

## Other causes

- **The application starts itself.** In a packaged application, `subprocess.run([sys.executable, ...])` starts the executable rather than Python. Guard the call with `if not getattr(sys, "frozen", False):`. `pyi-doctor check` reports this pattern.
- **The window appears only during the build.** pyi-doctor starts each build as a test and closes it if it is still running after the time limit.

If neither cause applies, open an [issue](https://github.com/sjw0328/pyi-doctor/issues) with a minimal example and the versions of pyi-doctor, Python and PyInstaller.

## Tested

pyi-doctor 2.3.3, PyInstaller 6.22.3. The results in the table were obtained under Wine 9: Windows Python 3.11 for the native builds, Linux with Python 3.13 for the cross builds. A Windows PC was not tested.

## Related

- [Build a Windows exe from macOS or Linux](01-windows-exe-from-mac-or-linux.md)
- [All guides](README.md)

---

<sub>Provided "AS IS" under the MIT License. pyi-doctor is rule-based and may miss problems.</sub>
